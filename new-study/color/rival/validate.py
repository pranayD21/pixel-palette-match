"""Synthetic ABI checks against Gen1's exhaustive squared-score oracle."""
import ctypes as ct
from itertools import product
from math import hypot
from pathlib import Path
from random import Random
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "gen1" / "color"))
from probe import PALETTE, chroma_terms, full_sq, lab, lightness_sq

byte = ct.c_uint8
buf = ct.POINTER(byte)
run = ct.CDLL(str(Path(sys.argv[1]).resolve())).rival
run.argtypes = [ct.c_size_t, buf, ct.c_size_t, buf, buf]
run.restype = ct.c_int


def packed(colors):
    return (byte * (3 * len(colors)))(*(v for rgb in colors for v in rgb))


def check(name, queries, palette):
    out = (byte * len(queries))()
    assert run(len(queries), packed(queries), len(palette), packed(palette), out) == 0
    labs = [(p, hypot(*p[1:])) for p in map(lab, palette)]
    for rgb, actual in zip(queries, out):
        q = lab(rgb)
        cq = hypot(*q[1:])
        expected = min(range(len(labs)), key=lambda i: full_sq(
            lightness_sq(q, labs[i][0]), chroma_terms(q, labs[i][0], cq, labs[i][1])))
        assert actual == expected, (name, rgb, actual, expected)
    print(f"{name}: {len(queries)} queries passed")


rng = Random(71104)
def random_rgb():
    return tuple(rng.randrange(256) for _ in range(3))


assert run(0, None, 0, None, None) == 0
one = packed([(0, 0, 0)])
out = (byte * 1)(173)
for args in ((1, one, 0, one, out), (1, one, 257, one, out),
             (1, None, 1, one, out), (1, one, 1, None, out),
             (1, one, 1, one, None), (ct.c_size_t(-1).value, one, 1, one, out)):
    assert run(*args) != 0
assert out[0] == 173
check("singleton", [(0, 0, 0), (255, 255, 255)], [(0, 0, 0)])
check("index 255 / duplicate / repeat", [(255, 255, 255), (0, 0, 0)] * 70,
      [(0, 0, 0)] * 255 + [(255, 255, 255)])
check("xterm synthetic", [random_rgb() for _ in range(1024)]
      + [(g, g, g) for g in range(256)] + list(PALETTE), PALETTE)
palette = [random_rgb() for _ in range(73)]
check("arbitrary palette", [random_rgb() for _ in range(512)] + palette * 2, palette)
palette = sorted((abs(lab(rgb)[0] - 50), rgb)
                 for rgb in product(range(0, 256, 13), repeat=3))[:85]
check("clustered lightness", [random_rgb() for _ in range(256)],
      [rgb for _, rgb in palette])
scratch = packed([(255, 255, 255), (0, 0, 0), (9, 8, 7)])
assert run(3, scratch, 2, packed([(0, 0, 0), (255, 255, 255)]), scratch) == 0
assert list(scratch[:3]) == [1, 0, 0]

# Include bytes on either side of the sRGB transfer branch, neutral neighbors,
# saturated opponents and high-chroma blue/purple rotation cases.
edge = list(product((0, 10, 11, 128, 254, 255), repeat=3))
check("transfer and hue edges", edge + edge[::-1], edge[::2] + edge[-2:])
