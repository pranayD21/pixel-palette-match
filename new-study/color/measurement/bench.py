"""Run serial paired exact-index measurements against an independent oracle file."""

import argparse
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import platform
from random import Random
import statistics
import subprocess
import time

PAIRS = 41
MODES = ("cold", "warm")
THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
               "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS", "RAYON_NUM_THREADS")


def confidence_rank(comparisons):
    """Largest rank with an exact lower binomial tail at most .05/comparisons."""
    tail = 0
    for rank in range(1, PAIRS + 1):
        tail += math.comb(PAIRS, rank - 1)
        if tail * 20 * comparisons > 2**PAIRS:
            if rank == 1:
                raise ValueError("too many comparisons for a positive confidence rank")
            return rank - 1
    raise ValueError("expected at least one comparison")


def summarize(ratios, rank):
    lower = sorted(ratios)[rank - 1]
    return {
        "median": float(statistics.median(ratios)),
        "lower": float(lower),
        "lower_exact": str(lower),
        "first_half": float(statistics.median(ratios[:20])),
        "last_half": float(statistics.median(ratios[20:])),
        "passed": lower >= 2,
    }


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sample(driver, inputs, adapter, warmup, minimum, env):
    command = [driver, *adapter, *inputs, str(warmup), str(minimum)]
    start = time.perf_counter_ns()
    result = subprocess.run(command, env=env, capture_output=True, text=True)
    elapsed = time.perf_counter_ns() - start
    if result.returncode:
        raise ValueError(result.stderr.strip() or f"worker exit {result.returncode}")
    return dict(json.loads(result.stdout), worker_wall_ns=elapsed)


def ordering(rng):
    for _ in range(PAIRS // 2):
        first = rng.choice(("AB", "BA"))
        yield first
        yield first[::-1]
    yield rng.choice(("AB", "BA"))


def collect(driver, inputs, adapters, seed, warmup, minimum, env):
    rng = Random(seed)
    schedules = [list(ordering(rng)) for _ in MODES]
    for pair, orders in enumerate(zip(*schedules), start=1):
        modes = list(zip(MODES, orders))
        if rng.getrandbits(1):
            modes.reverse()
        for mode, order in modes:
            counts = (warmup, minimum) if mode == "warm" else (0, 0)
            samples = {}
            for side in (*order, "floor"):
                try:
                    samples[side] = sample(driver, inputs, adapters[side], *counts, env)
                except (ValueError, OSError) as exc:
                    raise ValueError(f"{mode} pair {pair}, side {side}: {exc}") from exc
            fingerprints = {(s["n"], s["k"], s["checksum"]) for s in samples.values()}
            if len(fingerprints) != 1:
                raise ValueError(f"inconsistent worker inputs or outputs at {mode} pair {pair}")
            yield dict(mode=mode, pair=pair, order=order, samples=samples)


def score(rows, rank):
    times = {side: [Fraction(s["wall_ns"], s["calls"])
                    for s in (row["samples"][side] for row in rows)]
             for side in ("A", "B", "floor")}
    result = dict(
        candidate_first=sum(row["order"] == "AB" for row in rows),
        median_ns_per_call={side: float(statistics.median(values))
                            for side, values in times.items()},
        zero_timer_samples={side: values.count(0) for side, values in times.items()},
    )
    if result["zero_timer_samples"]["A"] or result["zero_timer_samples"]["B"]:
        return dict(result, passed=False, status="below_timer_resolution")
    ratios = [b / a for a, b in zip(times["A"], times["B"])]
    return dict(result, **summarize(ratios, rank), ratios=list(map(float, ratios)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("driver", type=Path)
    parser.add_argument("pixels", type=Path)
    parser.add_argument("palette", type=Path)
    parser.add_argument("expected", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("symbol")
    parser.add_argument("--rival", action="append", required=True, nargs=4,
                        metavar=("NAME", "LIBRARY", "SYMBOL", "ORDER_SEED"))
    parser.add_argument("--warmup", type=int, default=2)
    parser.add_argument("--min-wall-ns", type=int, default=1_000_000)
    args = parser.parse_args()

    try:
        if not (0 < args.warmup < 2**64 and 0 < args.min_wall_ns < 2**64):
            raise ValueError("warmup and min-wall-ns must be positive uint64 values")
        rivals = [(name, str(Path(lib).resolve()), symbol, int(seed))
                  for name, lib, symbol, seed in args.rival]
        if (len({r[0] for r in rivals}) != len(rivals)
                or len({r[3] for r in rivals}) != len(rivals)
                or any(not 0 <= r[3] < 2**64 for r in rivals)):
            raise ValueError("rival names and uint64 order seeds must each be distinct")
        rank = confidence_rank(len(MODES) * len(rivals))
        driver = str(args.driver.resolve())
        inputs = [str(path.resolve()) for path in (args.pixels, args.palette, args.expected)]
        candidate = str(args.candidate.resolve())
        harness = Path(__file__).resolve()
        paths = dict.fromkeys([driver, *inputs, candidate, *(r[1] for r in rivals),
                               str(harness), str(harness.with_name("paired.c"))])
        artifacts = {path: sha256(path) for path in paths}
        limits = dict.fromkeys(THREAD_VARS, "1")
        env = dict(os.environ, **limits)

        log = []
        comparisons = {}
        for name, lib, symbol, seed in rivals:
            adapters = {"A": (candidate, args.symbol), "B": (lib, symbol), "floor": ("-", "-")}
            try:
                rows = list(collect(driver, inputs, adapters, seed, args.warmup,
                                    args.min_wall_ns, env))
            except (ValueError, OSError) as exc:
                raise ValueError(f"{name}: {exc}") from exc
            log.extend(dict(row, rival=name) for row in rows)
            comparisons[name] = dict(library=lib, symbol=symbol, seed=seed,
                                     modes={mode: score([r for r in rows if r["mode"] == mode],
                                                        rank) for mode in MODES})

        if any(sha256(path) != digest for path, digest in artifacts.items()):
            raise ValueError("benchmark artifacts changed during the run")
    except (ValueError, OSError) as exc:
        parser.error(str(exc))

    canonical_log = json.dumps(log, sort_keys=True, separators=(",", ":")).encode()
    print(json.dumps(dict(
        schema_version=1, lower_order_rank=rank,
        simultaneous_confidence_at_least=0.95,
        passed=all(s["passed"] for c in comparisons.values() for s in c["modes"].values()),
        candidate=dict(library=candidate, symbol=args.symbol), comparisons=comparisons,
        driver=driver, inputs=dict(zip(("pixels", "palette", "expected"), inputs)),
        warmup=args.warmup, min_wall_ns=args.min_wall_ns, thread_env=limits,
        host=dict(platform=platform.platform(), machine=platform.machine(),
                  python=platform.python_version()),
        artifact_sha256=artifacts, log_sha256=hashlib.sha256(canonical_log).hexdigest(),
        log=log,
    ), indent=2))


if __name__ == "__main__":
    main()
