# Development RGB hue audit

The public `angular()` entry point agreed with the independent exhaustive CIEDE2000 oracle on **110,592 remapping decisions** across the nine combinations of the three development images and three development palettes. The original pixel order was preserved in each run. The audit also evaluated the raw algebraic score on all **16,515,072** image–palette pairs, including pairs the production selector would screen out. It found zero raw winner mismatches and zero adjacent strict score inversions when palette entries were sorted by their oracle score. The audit used only RGB inputs from `data/dev`.

The approximation does change individual scores. The largest observed absolute score difference was **7.06699665898e-7 in squared ΔE₀₀**, for pixel RGB `(127,199,225)` against palette RGB `(0,0,240)`. The largest difference between the production trigonometric path and the oracle was 9.09494701773e-12. The smallest squared winner gap across all nine runs was 0.000150031793851, at coffee pixel 14623 against astronaut palette entries 63 and 79. Some fixtures exercised the achromatic and near-antipodal branches. None entered the positive-cosine near-wrap fallback. The closest eligible midpoint had `|sin(m)| = 1.28181615853e-7`, just outside the `1e-7` threshold.

## Hue identity

Let `u, v` be the two normalized chroma vectors after the common CIEDE2000 stretch in the a direction. Let δ be the signed shortest hue difference in (−π, π), and m the corresponding circular midpoint. Then

```text
u + v = 2 cos(δ/2) (cos(m), sin(m))
||u − v|| = 2 |sin(δ/2)|
det(u, v) = sin(δ)
```

The bisector recovers the midpoint because `cos(δ/2) > 0`. The determinant supplies the sign of the hue chord because δ and `sin(δ)` have the same sign throughout the open interval, with zero chord for coincident hues. This sign matters in the rotation cross term. Multiplying the signed chord by `sqrt(C1' C2')` gives the published ΔH′ numerator. The angle recurrences evaluate the harmonics in T, and the constants expand the phases −30°, +6° and −63°. An achromatic operand makes ΔH′ and the cross term zero.

At a 180° separation the bisector is undefined and a conventional branch determines m. The `len2 < 1e-6` fallback covers exact opposition and neighborhoods within about 0.0573° of opposition. The midpoint’s sine can also change sign at the positive horizontal axis. T is periodic there, while the Gaussian uses the unwrapped difference from 275°. The near-wrap fallback preserves the convention of the trigonometric path at this boundary.

## Rotation interpolation

For m in degrees, the table variable is `x = cos(m − 275°)`. The interpolated function is

```text
F(x) = sin((π/3) exp(−(180 acos(x)/(25π))²)).
```

For m in [95°, 360°), `acos(x)` returns the unsigned distance to 275°. For the additional table region (90°, 95°), the cosine folds that distance across 180°. Both rotation factors there are below 6e-22. In the omitted first quadrant [0°, 90°], the published factor is below 2e-24. The quadrant cutoff and fold therefore have negligible score effect at the precision of the screening margins.

The harness sampled 2,098,176 cell-local points, including both representations of internal boundaries. Its maximum absolute difference between the compiled table polynomial and F was **4.53590054406e-10**, at x = 1 in the last cell.

A conservative real-arithmetic bound for the ideal interpolant follows from the four Chebyshev roots per cell. Their monic nodal product has supremum `(1/1024)^4 / 8` on the cell. For cells in [−1, −0.5], F is below `1.1e-10`. Each of the four cardinal polynomials is bounded by 7/4 using its discrete cosine expansion, so the error there is below `8.8e-10`.

For cells in [−0.5, 1], use the analytic continuation of `g(z) = acos(z)^2 = 4 asin(sqrt((1−z)/2))^2`. Its series in `(1−z)/2` has nonnegative coefficients and converges inside the disks of radius R = 1/16 about any real x in [−0.5, 1]. On each disk, the series bounds `|g(z) − g(x)|` by `g(x−R) − g(x)`. For x ≤ 0.75 this increment is at most `5.3 R` by the real derivative bound on [−0.5625, 0.75]. Since `g(0.75) > 5.3 R`, the real part stays positive. For x ≥ 0.75 the increment is below `2.3 R` by the derivative bound on [0.6875, 1]. Thus `|F(z)| < 6` on all disks, using `|sin(w)| ≤ sinh(|w|)` and `|w| ≤ (π/3) exp((180/(25π))² 2.3 R)`. Cauchy’s derivative estimate and the real interpolation remainder give

```text
max |F − interpolant| ≤ 6 / (8 (1024 R)^4) < 4.48e-8.
```

The sRGB→Lab coefficients bound the three cube-root response values between 4/29 and 1.000001. Consequently `C' < 670` even with the maximum 1.5 a-channel stretch, `|ΔC'/S_C| < 2/.045`, and `|ΔH'/S_H| < 1340` since `T ≥ .07`. The ideal rotation approximation alone therefore perturbs the squared score by less than **0.0054**, including the quadrant effects. This bound covers interpolation in real arithmetic. The table and score sweeps measure finite-precision behavior separately.

## Selection implications

In real arithmetic the three screens give lower bounds on the full score. Completing the square gives the chroma bound using `|R_T| ≤ sqrt(3) A`, where A is the chroma amplitude. The joint bound uses the same inequality on the minimum eigenvalue of the quadratic form, `T ≤ 1.93`, and the hue chord identity `ΔH'^2 = ||p' − q'||² − (C2' − C1')²` for the stretched chroma coordinates. The strict screen comparison allows up to 0.025 of incumbent underestimate. If the incumbent and candidate scores each differ from their full scores by at most 0.025, a separation of at least 0.05 cannot reverse their strict order, apart from exact equality at the error bound. The interpolation contribution stays strictly inside these margins. Within 0.05 the implementation refreshes both scores before comparing, preserving its first-index tie rule.

The binary64 audit establishes agreement on the nine development jobs. An all-RGB8 correctness claim would also require bounding floating-point errors in the chord, bisector and table evaluation and resolving any branch or tie differences between the production trigonometric scorer and the independent oracle. The development fixtures contain no remapping counterexample.

## Reproduce

From this directory, run the harness with the same floating-point contraction setting used to produce the recorded output.

```sh
cc -O2 -std=c11 -Wall -Wextra -Werror -ffp-contract=off audit.c -lm -o audit
./audit ../../data/dev
rm audit
```
