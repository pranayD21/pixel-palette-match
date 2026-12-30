"""Seeded development checks against native exhaustive and Gen1 Python."""
import ctypes as c
import os
from pathlib import Path
from random import Random
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[1] / "gen1/color"))
import probe

U8 = c.c_uint8
PTR = c.POINTER(U8)


def load(path, exhaustive=False):
    flags = ["-std=c11", "-O3", "-fno-fast-math", "-ffp-contract=off",
             "-Wall", "-Wextra", "-Werror", "-shared", "-fPIC"]
    if exhaustive:
        flags += ["-DCOLOR_EXHAUSTIVE"]
    subprocess.run(shlex.split(os.environ.get("CC", "cc")) + flags
                   + [str(here / "prune.c"), "-lm", "-o", str(path)], check=True)
    library = c.CDLL(str(path))
    solve = library.prune
    solve.argtypes = [c.c_size_t, PTR, c.c_size_t, PTR, PTR]
    solve.restype = c.c_int
    return solve


def packed(colors):
    return (U8 * (3 * len(colors)))(*(v for rgb in colors for v in rgb))


def run(solve, pixels, palette):
    out = (U8 * len(pixels))()
    assert solve(len(pixels), packed(pixels), len(palette), packed(palette), out) == 0
    return bytes(out)


def python_winners(pixels, palette):
    labs = [probe.lab(rgb) for rgb in palette]
    return bytes(min(range(len(labs)), key=lambda i: probe.full_sq(
                     probe.lightness_sq(query, labs[i]),
                     probe.chroma_terms(query, labs[i], probe.hypot(*query[1:]),
                                        probe.hypot(*labs[i][1:]))))
                 for query in map(probe.lab, pixels))


def validate(prune, exhaustive):
    rng = Random(20261229)

    def rgb():
        return tuple(rng.randrange(256) for _ in range(3))

    assert prune(0, None, 2, packed([(0, 0, 0)] * 2), None) == 0
    assert prune(1, None, 2, packed([(0, 0, 0)] * 2), (U8 * 1)()) != 0
    assert prune(0, None, 1, None, None) != 0
    assert prune(0, None, 257, None, None) != 0
    assert prune(c.c_size_t(-1).value, None, 2, None, None) != 0
    assert run(prune, [(255, 255, 255)], [(0, 0, 0)] * 255 + [(255, 255, 255)]) == b"\xff"
    assert run(prune, [(5, 6, 7)] * 100, [(5, 6, 7)] * 256) == bytes(100)

    neutral = [(i, i, i) for i in range(256)]
    cases = [(list(probe.PALETTE), neutral + [rgb() for _ in range(2048)])]
    for k in range(2, 257):
        palette = [rgb() for _ in range(k)]
        if k % 2 == 0:
            palette[-1] = palette[0]
        pixels = [rgb() for _ in range(72)] + palette
        pixels += [pixels[i % 9] for i in range(56)]
        cases.append((palette, pixels))
    cases += [(neutral, [rgb() for _ in range(1024)]),
              ([(r, g, b) for r in range(124, 132) for g in range(124, 132)
                for b in range(124, 128)], [rgb() for _ in range(512)]),
              ([(21, 47, 117), (21, 47, 117)], [rgb() for _ in range(63)])]

    # A just-lighter pixel seeds the later duplicate, on the left of the split.
    duplicate = (91, 128, 12)
    assert run(prune, [(91, 129, 12)], [duplicate, (0, 0, 0), duplicate]) == b"\0"
    # Both endpoints are representable as keys, even on the very first probe.
    endpoints = [(0, 0, 0), (255, 255, 255)] * 64
    cases.append(([(255, 255, 255), (0, 0, 0)], endpoints))
    total = pairs = python_total = 0
    for index, (palette, pixels) in enumerate(cases):
        actual = run(prune, pixels, palette)
        expected = run(exhaustive, pixels, palette)
        assert actual == expected, (index, next(i for i, (a, b) in
                                                   enumerate(zip(actual, expected)) if a != b))
        if index == 0 or index % 16 == 0 or index >= 256:
            sample = pixels[:384]
            assert actual[:len(sample)] == python_winners(sample, palette), index
            python_total += len(sample)
        total += len(pixels)
        pairs += len(pixels) * len(palette)
    print(f"{len(cases)} development cases, {total:,} pixels, "
          f"{pairs:,} exhaustive pairs, {python_total:,} Python cross-checks")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        validate(load(Path(tmp) / "prune.so"), load(Path(tmp) / "exhaustive.so", True))
