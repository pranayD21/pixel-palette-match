"""Development correctness and operation-count probe, with no clock access."""
import ctypes
import json
import sys
from itertools import product
from math import atan2, cos, degrees, exp, hypot, radians, sin, sqrt
from pathlib import Path
from random import Random
from statistics import mean

LEVELS = (0, 95, 135, 175, 215, 255)
GRAYS = tuple(range(8, 239, 10))
PALETTE = tuple(product(LEVELS, repeat=3)) + tuple((g, g, g) for g in GRAYS)
GUARD = 1e-9


def lab(rgb):
    def linear(value):
        value /= 255
        return value / 12.92 if value <= .04045 else ((value + .055) / 1.055)**2.4

    r, g, b = map(linear, rgb)
    xyz = ((.4124564*r + .3575761*g + .1804375*b)/.95047,
           .2126729*r + .7151522*g + .0721750*b,
           (.0193339*r + .1191920*g + .9503041*b)/1.08883)
    d = 6/29
    x, y, z = (v**(1/3) if v > d**3 else v/(3*d*d) + 4/29 for v in xyz)
    return 116*y-16, 500*(x-y), 200*(y-z)


def lightness_sq(p, q):
    center_sq = ((p[0]+q[0])/2-50)**2
    return ((q[0]-p[0])/(1+.015*center_sq/sqrt(20+center_sq)))**2


def amplitude(chroma):
    power = chroma**7
    return sqrt(power/(power+25**7))


def chroma_terms(p, q, c1, c2):
    _, a1, b1 = p
    _, a2, b2 = q
    stretch = 1+.5*(1-amplitude((c1+c2)/2))
    a1, a2 = a1*stretch, a2*stretch
    cp1, cp2 = hypot(a1, b1), hypot(a2, b2)
    center = (cp1+cp2)/2
    c = (cp2-cp1)/(1+.045*center)
    return a1, b1, a2, b2, cp1, cp2, center, c


def full_sq(light, terms):
    a1, b1, a2, b2, cp1, cp2, center, c = terms
    h1 = degrees(atan2(b1, a1)) % 360 if cp1 else 0.
    h2 = degrees(atan2(b2, a2)) % 360 if cp2 else 0.
    diff, mid = h2-h1, (h1+h2)/2
    if not (cp1 and cp2):
        diff, mid = 0., h1+h2
    elif abs(diff) > 180:
        diff += -360 if diff > 0 else 360
        mid += 180 if mid < 180 else -180
    t = (1-.17*cos(radians(mid-30))+.24*cos(radians(2*mid))
         +.32*cos(radians(3*mid+6))-.20*cos(radians(4*mid-63)))
    h = 2*sqrt(cp1*cp2)*sin(radians(diff/2))/(1+.015*center*t)
    rotation = -2*amplitude(center)*sin(radians(60*exp(-((mid-275)/25)**2)))
    return light+c*c+h*h+rotation*c*h


def chroma_bound(light, terms, amp):
    c = terms[-1]
    return light+(1-.75*amp**2)*c*c


def joint_bound(light, terms, amp):
    a1, b1, a2, b2, cp1, cp2, center, c = terms
    hue_sq = max(0., (a2-a1)**2+(b2-b1)**2-(cp2-cp1)**2)
    return light+(1-sqrt(.75)*amp)*(c*c+hue_sq/(1+.015*center*1.93)**2)


def seed_index(rgb):
    cube = 0
    for channel in rgb:
        cube = 6*cube+min(range(6), key=lambda i: abs(channel-LEVELS[i]))
    gray = 216+min(range(24), key=lambda i: abs(sum(rgb)-3*GRAYS[i]))

    def rgb_sq(i):
        return sum((a-b)**2 for a, b in zip(rgb, PALETTE[i]))

    return min((cube, gray), key=rgb_sq)


def evaluate(query, palette, seed):
    query_chroma = hypot(*query[1:])
    lights = [lightness_sq(query, p) for p, _ in palette]
    terms = [chroma_terms(query, p, query_chroma, cp) for p, cp in palette]
    scores = [full_sq(light, term) for light, term in zip(lights, terms)]
    amps = [amplitude(term[-2]) for term in terms]
    chroma = [chroma_bound(l, t, a) for l, t, a in zip(lights, terms, amps)]
    joint = [joint_bound(l, t, a) for l, t, a in zip(lights, terms, amps)]
    excess = max(max(l, c, j)-s for l, c, j, s in zip(lights, chroma, joint, scores))
    assert excess <= GUARD, excess

    oracle = min((s, i) for i, s in enumerate(scores))
    counts = []
    for stages in (1, 2, 3):
        best = (scores[seed], seed)
        chroma_work, hue_bound_work, full_work = 0, 0, 1
        for i, light in enumerate(lights):
            if i == seed or light > best[0]+GUARD:
                continue
            chroma_work += 1
            if stages >= 2 and chroma[i] > best[0]+GUARD:
                continue
            if stages == 3:
                hue_bound_work += 1
                if joint[i] > best[0]+GUARD:
                    continue
            full_work += 1
            best = min(best, (full_sq(light, terms[i]), i))
        assert best == oracle, (query, seed, best, oracle)
        counts.append((chroma_work+1, hue_bound_work, full_work))
    return counts, excess, oracle[1] != seed


def summarize(queries, labs):
    palette = [(p, hypot(*p[1:])) for p in labs]
    results = [evaluate(query, palette, seed) for query, seed in queries]
    output = {
        "queries": len(results),
        "brute_pairs": len(palette)*len(results),
        "rgb_or_fixed_seed_misses": sum(row[2] for row in results),
        "max_bound_minus_score_sq": max(row[1] for row in results),
        "stages": {},
    }
    for name, stage in zip(("light", "light_chroma", "light_chroma_hue"),
                           zip(*(row[0] for row in results))):
        chroma, hue, full = zip(*stage)
        output["stages"][name] = {
            "chroma_terms": sum(chroma),
            "joint_bound_evaluations": sum(hue),
            "full_evaluations": sum(full),
            "mean_full": round(mean(full), 3),
            "max_full": max(full),
            "full_eliminated_percent": round(100*(1-mean(full)/len(palette)), 3),
        }
    return output


def score(p, q):
    return sqrt(full_sq(lightness_sq(p, q), chroma_terms(p, q, hypot(*p[1:]), hypot(*q[1:]))))


def main():
    rows = [list(map(float, line.split())) for line in Path(sys.argv[1]).read_text().splitlines()
            if line.strip()]
    assert len(rows) == 34
    error = max(abs(score(row[:3], row[3:6])-row[6]) for row in rows)
    assert error < 5e-5, error
    rng = Random(20261229)
    groups = {
        "uniform_rgb": [tuple(rng.randrange(256) for _ in range(3)) for _ in range(2048)],
        "neutral_axis": [(g, g, g) for g in range(256)],
        "palette_exact": PALETTE,
        "palette_jitter": [tuple(max(0, min(255, v+rng.randint(-12, 12))) for v in rgb)
                           for rgb in PALETTE],
        "cube_axis_midpoints": [(a, b, (c+d)//2) for a, b in product(LEVELS, repeat=2)
                                for c, d in zip(LEVELS, LEVELS[1:])],
    }
    palette = list(map(lab, PALETTE))
    queries = {name: [(lab(rgb), seed_index(rgb)) for rgb in values]
               for name, values in groups.items()}
    xterm = {name: summarize(values, palette) for name, values in queries.items()}
    native = None
    if len(sys.argv) == 3:
        library = ctypes.CDLL(str(Path(sys.argv[2]).resolve()))
        reference = library.reference
        reference.argtypes = [ctypes.c_double] * 6
        reference.restype = ctypes.c_double
        native_error = max(abs(reference(*row[:6])-row[6]) for row in rows)
        assert native_error < 5e-5, native_error
        max_error = 0.
        winner_mismatches = 0
        for values in queries.values():
            for query, _ in values:
                c_scores = [reference(*query, *p) for p in palette]
                py_scores = [score(query, p) for p in palette]
                max_error = max(max_error, max(abs(a-b) for a, b in zip(c_scores, py_scores)))
                winner_mismatches += (min(range(len(palette)), key=c_scores.__getitem__)
                                      != min(range(len(palette)), key=py_scores.__getitem__))
        assert max_error < 1e-10 and winner_mismatches == 0, (max_error, winner_mismatches)
        native = {"sharma_max_error": native_error, "xterm_max_distance_error": max_error,
                  "xterm_winner_mismatches": winner_mismatches}

    # Same-L* adversaries, including zero chroma, blue-region rotation and a duplicate.
    hues = tuple(range(0, 360, 5))+(1e-10, 180-1e-10, 180+1e-10, 360-1e-10)
    ring = [(50, r*cos(radians(h)), r*sin(radians(h)))
            for r, h in product((2.5, 40, 100), hues)]
    stress = [(50, 0, 0)]+ring+[ring[0]]
    neutral = [(l, 0, 0) for l in (0, 50, 100)]
    direct = score(neutral[0], neutral[2])
    via_middle = score(neutral[0], neutral[1])+score(neutral[1], neutral[2])
    assert direct > via_middle
    print(json.dumps({
        "sharma_vectors": len(rows), "sharma_max_error": error, "native_reference": native,
        "triangle_counterexample": {"direct": direct, "via_middle": via_middle},
        "xterm": xterm,
        "equal_lightness_stress": summarize([(p, len(stress)-1) for p in stress[:-1]], stress),
    }, indent=2))


if __name__ == "__main__":
    main()
