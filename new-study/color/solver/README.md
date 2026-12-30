# Gen4 native CIEDE2000 palette matcher

`prune` matches packed 8-bit sRGB pixels against an ordered, packed 8-bit
sRGB palette of 2–256 entries. It writes one zero-based byte index per
pixel, minimizing the binary64 squared CIEDE2000 score with unit weights
and the Gen1 Sharma hue convention. Equal scores select the lowest
original index. Each call prepares its own palette and has no shared
mutable state. The header specifies buffer and return-value requirements.

Build with a C11 compiler and strict floating-point options. For example,
from this directory:

```sh
cc -std=c11 -O3 -fno-fast-math -ffp-contract=off -fPIC -shared prune.c -lm -o prune.so
python3 validate.py
```

## Search

The matcher converts the palette to D65 Lab before searching, caches raw
Lab chromas, and memoizes the sRGB transfer function per channel value.
It sorts the palette by L* and binary-searches for the two bracketing
entries. The entry with the smaller lightness bound seeds the full score.
Each side then scans outwards. The cascade applies the Gen1 lightness,
chroma, and joint chroma–hue bounds in that order. Survivors reuse their
adjusted chromas and receive the full hue-dependent score.

For a fixed query L*, the lightness bound increases in either scan
direction. Write its square root as `d / S_L` with
`d = |L_query - L_candidate|` and
`S_L = 1 + .015 u² / sqrt(20 + u²)`, where `u` is the mean
lightness minus 50. The magnitude of the derivative of
`u² / sqrt(20 + u²)` is at most `sqrt(32/27)`. Consequently
`|dS_L/dd| < .0082` and `d < 101` throughout the sRGB gamut.
Since `S_L >= 1`, the derivative of `d / S_L` is positive.
A lightness rejection therefore ends that side's scan.

Each rejection requires a bound strictly above the incumbent plus
`1e-7 + 1e-10 * incumbent` in squared ΔE units. The absolute slack
covers near-zero scores and cancellation in the chord calculation, and
the relative slack grows with the incumbent. This is a conservative
engineering guard for the strict binary64 build, supported by
development validation. A rigorous outward-rounded enclosure of the
arithmetic and platform libm remains open.

Images of at least 64 pixels use a 16 KiB direct-mapped RGB cache.
An exact key match skips both Lab conversion and search. A collision
replaces one entry and only affects reuse. Scratch storage is bounded
independently of the image size.

## Development validation

The validator builds both the staged matcher and a native exhaustive
scan with the same score kernel. It compares the complete output
buffers across all palette sizes, including repeated pixels, duplicate
entries, byte endpoints, narrow-gamut palettes, grayscale, and xterm
colors. It separately compares a deterministic sample with the Gen1
Python exhaustive formula. The suite uses development data only and
collects no timings.
