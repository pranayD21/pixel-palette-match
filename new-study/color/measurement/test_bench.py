"""Exercise the native ABI with shared-library stubs only."""
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

HERE = Path(__file__).resolve().parent
STUB = """
#include <stddef.h>
#include <stdint.h>
int good(size_t n, const uint8_t *p, size_t k, const uint8_t *pal, uint8_t *out)
{
    for (size_t i = 0; i < n; ++i)
        out[i] = (p[3*i] + pal[0]) % k;
    return 0;
}
int partial(size_t n, const uint8_t *p, size_t k, const uint8_t *pal, uint8_t *out)
{
    return good(n - 1, p, k, pal, out);
}
int stale(size_t n, const uint8_t *p, size_t k, const uint8_t *pal, uint8_t *out)
{
    static int called;
    return called++ ? 0 : good(n, p, k, pal, out);
}
int error(size_t n, const uint8_t *p, size_t k, const uint8_t *pal, uint8_t *out)
{
    return good(n, p, k, pal, out) + 7;
}
"""


class BenchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.dir = Path(cls.tmp.name)
        cls.driver = cls.dir / "paired"
        cc = shlex.split(os.environ.get("CC", "cc"))
        flags = ["-std=c11", "-O3", "-Wall", "-Wextra", "-Werror"]
        dl = [] if sys.platform == "darwin" else ["-ldl"]
        subprocess.run(cc + flags + [HERE / "paired.c", "-o", cls.driver] + dl, check=True)
        stub = cls.dir / "stub.c"
        stub.write_text(STUB)
        cls.lib = cls.dir / "stub.so"
        subprocess.run(cc + flags + ["-shared", "-fPIC", stub, "-o", cls.lib], check=True)
        (cls.dir / "pixels").write_bytes(bytes([0, 0, 0, 254, 0, 0]) * 128)
        (cls.dir / "palette").write_bytes(bytes([1]) * 768)
        (cls.dir / "expected").write_bytes(bytes([1, 255]) * 128)

    def bench(self, rival="good"):
        return subprocess.run([
            sys.executable, HERE / "bench.py", self.driver,
            "pixels", "palette", "expected", self.lib, "good",
            "--rival", "stub", self.lib, rival, "42",
            "--warmup", "1", "--min-wall-ns", "1000",
        ], cwd=self.dir, capture_output=True, text=True)

    def test_paired_log_and_floor(self):
        result = self.bench()
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        log = report["log"]
        canonical = json.dumps(log, sort_keys=True, separators=(",", ":")).encode()
        self.assertEqual(report["log_sha256"], hashlib.sha256(canonical).hexdigest())
        self.assertEqual(report["lower_order_rank"], 14)
        self.assertEqual(len(log), 82)
        for mode in ("cold", "warm"):
            rows = [row for row in log if row["mode"] == mode]
            self.assertEqual(len(rows), 41)
            for left, right in zip(rows[::2], rows[1::2]):
                self.assertNotEqual(left["order"], right["order"])
            for row in rows:
                for side in ("A", "B", "floor"):
                    sample = row["samples"][side]
                    self.assertEqual(sample["checksum"], log[0]["samples"]["A"]["checksum"])
                    if mode == "cold":
                        self.assertEqual(sample["calls"], 1)
                        self.assertEqual(sample["warmup_calls"], 0)
                    else:
                        self.assertGreaterEqual(sample["wall_ns"], 1000)
                        self.assertEqual(sample["warmup_calls"], 1)

    def test_rejects_wrong_or_incomplete_output_and_error(self):
        for symbol, message in (("partial", "index mismatch"), ("stale", "index mismatch"),
                                ("error", "returned 7")):
            with self.subTest(symbol=symbol):
                result = self.bench(symbol)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
                self.assertEqual(result.stdout, "")

    def test_exact_rank_and_twofold_boundary(self):
        from fractions import Fraction
        from bench import confidence_rank, summarize

        self.assertEqual(confidence_rank(1), 15)
        self.assertEqual(confidence_rank(2), 14)
        self.assertTrue(summarize([Fraction(2)] * 41, 14)["passed"])
        below_two = Fraction(2**60 - 1, 2**59)
        self.assertFalse(summarize([below_two] * 14 + [Fraction(2)] * 27, 14)["passed"])
