"""Executable reference for the conditional certificate in README.md."""
from fractions import Fraction
from math import inf, nextafter, sqrt

ROTATION_FACTOR = Fraction(1732051, 10**6)
CHORD_PAD = Fraction(1, 2**12)
DIVISION_PAD = Fraction(1, 2**28)
SCORE_PAD = Fraction(1, 2**27)


def downward(value):
    rounded = float(value)
    return nextafter(rounded, -inf) if Fraction(rounded) > value else rounded


def lower_bounds(light, terms, amplitude):
    """Return chroma and joint lower endpoints for a shared Gen1 prefix."""
    a1, b1, a2, b2, cp1, cp2, center, c = terms
    if not (0 <= light <= 65536 and 0 <= amplitude <= 1
            and 0 <= cp1 <= 512 and 0 <= cp2 <= 512 and 0 <= center <= 512
            and all(abs(v) <= 512 for v in (a1, b1, a2, b2, c))):
        return -inf, -inf

    light, amplitude = Fraction(light), Fraction(amplitude)
    a1, b1, a2, b2, cp1, cp2, center, c = map(Fraction, terms)
    midpoint = ROTATION_FACTOR * amplitude * abs(c) / 2
    chroma = light + c*c - midpoint*midpoint - SCORE_PAD

    if not (cp1 and cp2):
        return downward(chroma), downward(chroma)

    chord = (a2-a1)**2 + (b2-b1)**2 - (cp2-cp1)**2
    denominator = 1 + Fraction(3, 100)*center + Fraction(1, 2**40)
    hue_sq = max(0, (chord-CHORD_PAD)/denominator**2 - DIVISION_PAD)

    hue_floor = Fraction(nextafter(sqrt(float(hue_sq)), 0.0))
    if hue_floor < 0 or hue_floor*hue_floor > hue_sq:
        hue_floor = 0
    joint = chroma + max(0, hue_floor-midpoint)**2
    return downward(chroma), downward(joint)
