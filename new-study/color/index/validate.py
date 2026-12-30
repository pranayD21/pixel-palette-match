"""Build and check the native index on independently seeded development data."""
import ctypes as ct
import json
import os
from pathlib import Path
from math import hypot
from random import Random
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "gen1/color"))
import probe

FIELDS = """palette_conversions query_conversions tree_nodes tree_entry_visits
partition_tests partition_swaps cache_slots cache_rehash_slots cache_probes cache_hits
bound_checks pruned_nodes full_scores outputs""".split()


class Counts(ct.Structure):
    _fields_ = [(name, ct.c_uint64) for name in FIELDS]


U8 = ct.c_uint8
PTR = ct.POINTER(U8)


def packed(colors):
    return (U8 * (3 * len(colors)))(*(c for rgb in colors for c in rgb))


def build(path, audit=False):
    subprocess.run(shlex.split(os.environ.get("CC", "cc")) + [
        "-std=c11", "-O3", "-fno-fast-math", "-ffp-contract=off",
        "-Wall", "-Wextra", "-Werror", "-shared", "-fPIC",
    ] + (["-DINDEX_AUDIT"] if audit else []) + [
        str(HERE / "indexed.c"), "-lm", "-o", str(path),
    ], check=True)
    lib = ct.CDLL(str(path))
    lib.indexed.argtypes = [ct.c_size_t, PTR, ct.c_size_t, PTR, PTR]
    lib.indexed.restype = ct.c_int
    for fn in (lib.indexed_counted, lib.exhaustive_counted):
        fn.argtypes = lib.indexed.argtypes + [ct.POINTER(Counts)]
        fn.restype = ct.c_int
    return lib


def run(fn, pixels, palette):
    out = (U8 * len(pixels))()
    counts = Counts()
    assert fn(len(pixels), packed(pixels), len(palette), packed(palette),
              out, ct.byref(counts)) == 0
    return bytes(out), {name: getattr(counts, name) for name in FIELDS}


def validate(lib):
    rng = Random(413197)

    def random_rgb():
        return tuple(rng.randrange(256) for _ in range(3))

    palette = list(probe.PALETTE)
    uniform = [random_rgb() for _ in range(3072)]
    neutral = [(g, g, g) for g in range(256)]
    clustered = sorted(
        ((r, g, b) for r in range(3, 256, 11) for g in range(5, 256, 11)
         for b in range(7, 256, 11)),
        key=lambda p: abs(probe.lab(p)[0] - 61.25),
    )[:256]
    narrow = [(r, g, b) for r in range(105, 113) for g in range(181, 189)
              for b in range(27, 31)]
    cases = [
        ("xterm_uniform", uniform, palette),
        ("xterm_repeat", [uniform[i % 48] for i in range(8192)], palette),
        ("xterm_palette_and_neutral", palette + neutral, palette),
        ("clustered_lightness", [random_rgb() for _ in range(768)], clustered),
        ("narrow_lab", narrow + [random_rgb() for _ in range(512)], narrow),
        ("gray_palette", uniform[:512] + neutral, neutral),
        ("index_255", [(255, 255, 255), (0, 0, 0)] * 43,
         [(0, 0, 0)] * 255 + [(255, 255, 255)]),
        ("singleton", uniform[:64], [(34, 221, 67)]),
        ("cold_single_query", uniform[:1], palette),
    ]
    for k in (2, 7, 8, 9, 15, 16, 17, 31, 63, 127, 255, 256):
        p = [random_rgb() for _ in range(k - 1)]
        cases.append((f"random_palette_{k}", uniform[:96] + p, p + p[:1]))

    assert lib.indexed(0, None, 0, None, None) == 0
    one = packed([(0, 0, 0)])
    out = (U8 * 1)(177)
    for args in ((1, one, 0, one, out), (1, one, 257, one, out),
                 (1, None, 1, one, out), (1, one, 1, None, out),
                 (1, one, 1, one, None), (ct.c_size_t(-1).value, one, 1, one, out)):
        assert lib.indexed(*args) != 0
    assert out[0] == 177
    in_place = packed([(255, 255, 255), (0, 0, 0), (255, 255, 255)])
    assert lib.indexed(3, in_place, 2, packed([neutral[0], neutral[-1]]), in_place) == 0
    assert bytes(in_place[:3]) == b"\x01\x00\x01"

    results = {}
    for name, pixels, p in cases:
        actual, indexed = run(lib.indexed_counted, pixels, p)
        expected, exhaustive = run(lib.exhaustive_counted, pixels, p)
        assert actual == expected, name
        unique = list(dict.fromkeys(pixels))
        winners = dict(zip(pixels, expected))
        labs = [(lab, hypot(*lab[1:])) for lab in map(probe.lab, p)]
        for rgb in unique:
            query = probe.lab(rgb)
            chroma = hypot(*query[1:])
            scores = [probe.full_sq(probe.lightness_sq(query, color),
                                    probe.chroma_terms(query, color, chroma, raw_chroma))
                      for color, raw_chroma in labs]
            assert winners[rgb] == min(range(len(labs)), key=scores.__getitem__), (name, rgb)
        assert indexed["query_conversions"] == len(unique), name
        assert indexed["cache_hits"] == len(pixels) - len(unique), name
        assert exhaustive["full_scores"] == len(pixels) * len(p), name
        results[name] = dict(palette_size=len(p), pixels=len(pixels), unique=len(unique),
                             indexed=indexed, exhaustive=exhaustive,
                             unique_exhaustive_scores=len(unique) * len(p))
    return results


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(validate(build(Path(tmp) / "indexed.so", audit="--audit" in sys.argv)), indent=2))
