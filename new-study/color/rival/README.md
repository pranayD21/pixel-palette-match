# Native CIEDE2000 challenger

Build and verify with `make check` in this directory. The build uses Clang
and libm. Validation uses Python 3 and the repository's Gen1 color probe.
The shared library exports `int rival(size_t n, const uint8_t *pixels,
size_t k, const uint8_t *palette, uint8_t *out)` as declared in [rival.h](rival.h).

Each call includes the sRGB byte transfer table, D65 Lab conversion and
raw chroma preparation of the palette, lightness sorting, cache
initialization, query conversion and output writes. The cache is local to
the call, uses the full 24-bit RGB key, and recomputes on collisions. The
palette can contain 1–256 colors in arbitrary order and can change on any
call. Argmin compares squared scores and breaks exact computed ties by
original palette index.

Candidate blocks start closest in L* and advance outward. Two-lane binary64
SIMD computes normalized lightness, chroma adjustment arithmetic and the
final quadratic score. The arm64 build uses NEON square roots. Scalar libm
provides the powers, adjusted chromas, and transcendental hue terms. The
build disables fast math and FP contraction. No solver dependency is
required.

The lightness filter uses the Gen1 quadratic lower bound and its 1e−9
squared-score allowance. For the byte RGB domain, L* is in [0, 101) and
adjusted chromas are below 800. The normalized chroma term has magnitude
below 45. Using T ≥ 0.07 and the geometric-mean bound on the hue numerator
gives a normalized hue magnitude below 870. The final quadratic products
and partial sums are thus below 2²⁰ in magnitude, so their accumulated
binary64 rounding error is smaller than the allowance. The chroma–hue
quadratic remains nonnegative with ample margin because the computed
rotation magnitude is below 1.74. The outer block cutoff also uses
S_L < 2 on this lightness domain. The allowance only controls work
elimination. Final scores use strict ordering without a tie tolerance.

The C and Python libm paths can differ in last-place bits. Validation
checks winner parity on the listed synthetic cases. It does not certify
Python bitwise agreement for all RGB pairs or arbitrary libm versions.
