"""Verify the native Lab kernel and RGB-to-index ABI."""
import ctypes as ct
import hashlib
import math
from pathlib import Path
import sys

from mpmath import mp

from check import load, indices

SHARMA_SHA256 = "44aebb39107128328add54fbef5ac8ee89909e50508f448a1580adea2058a4b8"

CASES = (
    ("duplicates", [(120, 40, 200), (119, 40, 200)],
     [(0, 0, 0), (120, 40, 200), (120, 40, 200)], [1, 1]),
    ("neutral and transfer knees",
     [(0, 0, 0), (10, 10, 10), (11, 11, 11), (23, 23, 23), (255, 255, 255)],
     [(0, 0, 0), (10, 11, 10), (24, 24, 24), (255, 255, 255)], [0, 1, 1, 2, 3]),
    ("zero-degree hue wrap", [(68, 55, 58)], [(0, 0, 0), (90, 54, 65)], [1]),
    ("just below 180 degrees", [(68, 55, 58)], [(201, 151, 89), (39, 142, 129)], [1]),
    ("just above 180 degrees", [(68, 55, 58)], [(46, 217, 197), (189, 225, 78)], [1]),
    ("nonzero near tie", [(28, 28, 28)], [(27, 27, 27), (29, 29, 29)], [1]),
    ("full uint8 index range", [(250, 73, 16)], [(0, 0, 0)] * 255 + [(250, 73, 16)], [255]),
)


def rgb_lab(rgb):
    components = []
    for byte in rgb:
        value = mp.mpf(byte) / 255
        components.append(value / mp.mpf("12.92") if value <= mp.mpf(".04045")
                          else mp.root(((value + mp.mpf(".055")) / mp.mpf("1.055"))**12, 5))
    matrix = mp.matrix([list(map(mp.mpf, row.split())) for row in (
        ".4124564 .3575761 .1804375",
        ".2126729 .7151522 .0721750",
        ".0193339 .1191920 .9503041",
    )])
    cutoff = mp.mpf(6) / 29
    values = []
    for xyz, white in zip(matrix * mp.matrix(components), (".95047", "1", "1.08883")):
        v = xyz / mp.mpf(white)
        values.append(mp.cbrt(v) if v > cutoff**3 else v / (3 * cutoff**2) + mp.mpf(4) / 29)
    x, y, z = values
    return 116*y - 16, 500*(x-y), 200*(y-z)


def distance(p, q):
    # Compute the signed hue gap from dot/cross products and the mean hue
    # from the vector sum of the two unit directions.
    l1, a1, b1 = p
    l2, a2, b2 = q
    raw = (abs(mp.mpc(a1, b1)) + abs(mp.mpc(a2, b2))) / 2
    gain = (3 - mp.sqrt(raw**7 / (raw**7 + 25**7))) / 2
    u, v = mp.mpc(a1*gain, b1), mp.mpc(a2*gain, b2)
    cu, cv = abs(u), abs(v)
    if not (cu and cv):
        hue_delta = 0
        mean_hue = mp.arg(u + v) % (2*mp.pi)
    else:
        product = v * mp.conj(u)
        if product.imag == 0 and product.real < 0:
            hu, hv = (mp.arg(w) % (2*mp.pi) for w in (u, v))
            hue_delta, mean_hue = hv - hu, (hu + hv)/2
        else:
            hue_delta = mp.arg(product)
            mean_hue = mp.arg(u/cu + v/cv) % (2*mp.pi)
    cm, lm = (cu+cv)/2, (l1+l2)/2
    deg = mp.pi / 180
    t = 1 + sum(mp.mpf(weight) * mp.cos(order*mean_hue + phase*deg)
                for order, phase, weight in ((1, -30, "-.17"), (2, 0, ".24"),
                                             (3, 6, ".32"), (4, -63, "-.20")))
    angle = 60*deg * mp.exp(-((mean_hue/deg-275)/25)**2)
    rotation = -2*mp.sin(angle)*mp.sqrt(cm**7 / (cm**7 + 25**7))
    dl = (l2-l1)/(1+mp.mpf(".015")*(lm-50)**2/mp.sqrt(20+(lm-50)**2))
    dc = (cv-cu)/(1+mp.mpf(".045")*cm)
    dh = 2*mp.sqrt(cu*cv)*mp.sin(hue_delta/2)/(1+mp.mpf(".015")*cm*t)
    return mp.sqrt(dl**2+dc**2+dh**2+rotation*dc*dh)


def packed(colors):
    return bytes(channel for color in colors for channel in color)


def main():
    library, fixture_file = sys.argv[1:]
    native = load(library)
    lab_score = ct.CDLL(str(Path(library).resolve())).oracle_test_lab_distance
    lab_score.argtypes = [ct.c_double] * 6
    lab_score.restype = ct.c_double
    data = Path(fixture_file).read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHARMA_SHA256
    rows = [line.split() for line in data.decode().splitlines() if line.strip()]
    assert len(rows) == 34
    errors = []
    for row in rows:
        *pair, expected = map(float, row)
        error = abs(lab_score(*pair) - expected)
        assert math.isfinite(error) and error < 5e-5, (row, error)
        errors.append(error)
    print(f"Sharma: {len(errors)} Lab pairs, max absolute error {max(errors):.9g}")

    for name, pixels, palette, expected in CASES:
        got = indices(native, packed(pixels), packed(palette))
        assert list(got) == expected, (name, list(got), expected)
        for precision in (60, 100):
            with mp.workdps(precision):
                labs = list(map(rgb_lab, palette))
                for pixel, winner in zip(pixels, expected):
                    query = rgb_lab(pixel)
                    scores = [distance(query, entry) for entry in labs]
                    assert min(range(len(scores)), key=scores.__getitem__) == winner, name
                    if name == "nonzero near tie":
                        assert 0 < scores[0] - scores[1] < mp.mpf("0.00001")
        print(f"{name}: {list(got)}")

    assert native(0, None, 1, None, None) == -1
    assert native(1, None, 1, None, None) == -1
    assert native(0, None, 0, None, None) == -1
    assert native(0, None, 257, None, None) == -1
    palette = (ct.c_uint8 * 3)(0, 0, 0)
    assert native(0, None, 1, palette, None) == 0
    assert native(ct.c_size_t(-1).value, palette, 1, palette, palette) == -1


if __name__ == "__main__":
    main()
