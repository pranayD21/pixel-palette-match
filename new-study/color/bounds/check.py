"""Adversarial checks against the Gen1 binary64 squared-score oracle."""
import math
import sys
from itertools import product
from pathlib import Path
from random import Random
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "gen1/color"))
import probe

from certificate import lower_bounds


def pair(p, q):
    light = probe.lightness_sq(p, q)
    terms = probe.chroma_terms(p, q, math.hypot(*p[1:]), math.hypot(*q[1:]))
    amplitude = probe.amplitude(terms[-2])
    score = probe.full_sq(light, terms)
    chroma, joint = lower_bounds(light, terms, amplitude)
    assert chroma <= joint <= score, (p, q, chroma, joint, score)
    return score, chroma, joint


def perturbed(function, offset):
    def evaluate(*args):
        value = function(*args) + offset
        return max(0.0, value) if function is math.hypot else value
    return evaluate


def main():
    rng = Random(4104)
    corners = list(product((0, 1, 10, 11, 254, 255), repeat=3))
    rgb = [probe.lab(p) for p in corners + [(i, i, i) for i in range(256)]]
    palette = [probe.lab(p) for p in probe.PALETTE]
    palette.append(palette[0])  # Later duplicate deliberately seeds the tie.
    queries = rgb + [probe.lab(tuple(rng.randrange(256) for _ in range(3)))
                     for _ in range(64)]
    opposite = [(50., 0., 40.), (50., -0., -40.)]
    for epsilon in (0., -0., 2**-1074, -2**-1074, 2**-44, -2**-44, 1e-4, -1e-4):
        opposite.extend(((50., epsilon, -40.), (50., 40., epsilon),
                         (50., -40., epsilon), (50., epsilon, 40.)))
    stress = opposite + [(50., 0., 0.), (50., -0., -0.)]
    stress += [(50., 100., 100.), (50., math.nextafter(100., math.inf), 100.)]
    pair_count = improvements = 0
    for p, q in product(stress, repeat=2):
        _, chroma, joint = pair(p, q)
        improvements += joint > chroma
        pair_count += 1
    for offset in (-2**-41, 2**-41):
        altered = {name: perturbed(getattr(math, name), offset)
                   for name in ("atan2", "sin", "cos", "exp", "hypot")}
        with patch.multiple(probe, **altered):
            for p, q in product(stress, repeat=2):
                _, chroma, joint = pair(p, q)
                improvements += joint > chroma
                pair_count += 1
    for p in queries:
        rows = [pair(p, q) for q in palette]
        best = rows[-1][0], len(rows)-1
        for i, (score, chroma, joint) in enumerate(rows):
            if joint <= best[0]:
                best = min(best, (score, i))
            improvements += joint > chroma
        assert best == min((row[0], i) for i, row in enumerate(rows))
        pair_count += len(rows)
    assert improvements > 0
    assert lower_bounds(float("nan"), (0.,)*8, 0.) == (-math.inf, -math.inf)
    print(f"{pair_count} pair checks, {len(queries)} argmin checks, "
          f"{improvements} joint improvements over chroma")


if __name__ == "__main__":
    main()
