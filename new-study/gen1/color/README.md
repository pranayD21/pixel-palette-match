# Gen1 colorimetry discovery

**Candidate for a native prototype.** Match one 8-bit sRGB color to the nearest
entry in xterm's 240-color extension by CIEDE2000. The development probe
eliminated **97.096% of full pair evaluations** on seeded uniform RGB queries
and returned the same index as exhaustive search across all development
queries. The lower bounds are proved in real arithmetic. The Python guard
is empirical, so binary64 certification remains open.

## Workload and reference

Use xterm indices 16–255, comprising the six-level RGB cube and 24 gray
levels. Treat the bytes as sRGB, convert once to D65 CIELAB with the fixed
matrix and white point in the probe, use Sharma's hue convention and
unit parametric weights, and minimize the squared score with the lowest
palette index breaking exact score ties. This models truecolor-to-indexed
fallback where CIEDE2000 is the selected objective. The first 16 entries
vary by terminal theme. The study uses xterm's palette and an explicit
perceptual objective. [XTerm FAQ](https://invisible-island.net/xterm/xterm.faq.html#xterm_256color)
· [XTerm manual](https://invisible-island.net/xterm/manpage/xterm.pdf)
· [ISO/CIE 11664-6:2022](https://www.iso.org/standard/82662.html)

Sharma, Wu and Dalal give the computational form, hue-branch pitfalls and
34 four-decimal fixtures. Their discontinuity analysis matters at opposing
hues, so approximate neighborhood membership can change the answer. The
probe also demonstrates a triangle-inequality failure on neutral Lab
colors with L* = 0, 50, 100. The direct score is 100 and the two legs total
73.0385356358425. Ordinary metric VP-tree exclusion would need a different
justification. [Sharma paper and data](https://hajim.rochester.edu/ece/sites/gsharma/ciede2000/)
· [Discontinuity paper](https://hajim.rochester.edu/ece/sites/gsharma/papers/cic04ciede2000.pdf)

## Public baselines

| Implementation | Role and compatibility |
|---|---|
| [Culori nearest](https://github.com/danburzo/culori/blob/main/src/nearest.js) with [differenceCiede2000](https://github.com/danburzo/culori/blob/main/docs/api.md) | Direct public palette-search comparator. Computes a distance for each candidate and sorts results. A native exhaustive argmin is the stronger top-1 comparison. Feed identical Lab triplets and check hue and tie conventions first. |
| [Léonard's C kernel](https://github.com/michel-leonard/ciede2000-color-matching/blob/83cdecfecbca40e74caceb6b311a846ef0296f7a/ciede-2000.c) | Strong public scalar candidate. Uses explicit products for seventh powers and radians throughout. Reproduce with the upstream Sharma mean-hue switch, strict floating-point flags, cached raw chromas for both sides, and direct argmin. The checked upstream kernel here keeps its hue-boundary snap and performs its original arithmetic. |
| [Rust palette 0.7.7](https://docs.rs/crate/palette/0.7.7/source/src/lab.rs), [scikit-image 0.26](https://scikit-image.org/docs/stable/api/skimage.color.html#skimage.color.deltaE_ciede2000), [Colour](https://github.com/colour-science/colour/blob/develop/colour/difference/delta_e.py) | Additional production formula implementations. Include broadcasted full evaluation with a row argmin for batched queries. Establish agreement first since precision and near-180° branches can differ. |
| [VMAFx native backends](https://vmafx.dev/metrics/ciede/) | High-throughput public formula family with CPU SIMD work and CUDA, SYCL and HIP paths. The published measurement covers a paired-image metric with mixed precision and a different hue convention. Treat it as a kernel design reference and a candidate for an adapted baseline after output parity. |

The search found no apples-to-apples public ranking for strict binary64
Sharma-convention palette top-1. The scalar C candidate and a batched
native scan are the relevant high-performance baselines. An exact
precomputed one-byte index per 24-bit RGB query costs 16 MiB per palette,
plus construction and storage costs. Include that baseline when an
immutable palette can amortize table generation.

## Real-arithmetic pruning certificate

Let x, y, z be the normalized lightness, chroma and hue differences. Write
the squared score as D² = x² + y² + z² + Ryz. Let A be
sqrt(C̄′⁷/(C̄′⁷+25⁷)), where C̄′ is the adjusted mean chroma.
The rotation sine has argument in [0°, 60°], so |R| ≤ √3 A.

1. **Lightness.** Completing the square gives
   D² = x² + (z+Ry/2)² + (1−R²/4)y² ≥ x².
2. **Chroma.** The same identity gives
   D² ≥ x² + (1−3A²/4)y². Adjusted chromas and A require no hue angles.
3. **Joint bound.** Let v₁ and v₂ be the adjusted (a′, b) vectors and
   c₁′, c₂′ their lengths. The law of cosines gives
   ΔH′² = ‖v₂−v₁‖² − (c₂′−c₁′)². This also holds when either vector is zero.
   The hue weight satisfies 0.07 ≤ T ≤ 1.93 by bounding each cosine.
   Thus z² ≥ ΔH′²/(1+0.015·C̄′·1.93)². The minimum eigenvalue of the
   chroma–hue quadratic form is 1−|R|/2 ≥ 1−√3 A/2. Multiply this
   coefficient by the sum of y² and the lower bound on z², then add x².
   Apply this after the chroma bound, which can be tighter.

Seed with the nearest RGB cube point or gray entry under squared RGB
distance, then score it fully. Scan palette indices in order, dropping a
pair only when a bound strictly exceeds the current full score. Score
survivors using the original formula and compare (score, index). In exact
arithmetic, rejecting a candidate this way preserves both the argmin and
ties, including when the mean hue has a discontinuity.

The Python prototype precomputes every oracle and bound and replays the
decisions, so its counters describe the staged algorithm rather than the
work done by the script. The 1e-9 guard is in squared ΔE units. To certify
a native implementation, establish outward lower enclosures and an
upper enclosure of the incumbent score under the chosen oracle, and
evaluate uncertain pairs fully. Analytic bounds alone do not bound libm
and arithmetic errors. Pin the score kernel and tie convention, including
the behavior when finite-precision square roots would merge distinct
squared scores.

## Development evidence

Mean number of full evaluations per query, including the seed. Each
xterm exhaustive scan uses 240 evaluations. The synthetic stress palette
has 230 entries with equal L*, including an exact duplicate. All rows are
development data.

| Queries | N | Lightness | + Chroma | + Joint |
|---|---:|---:|---:|---:|
| Uniform RGB, seeded | 2,048 | 38.041 | 19.303 | 6.969 |
| All neutral RGB bytes | 256 | 4.996 | 1.035 | 1.035 |
| Exact palette colors | 240 | 1.000 | 1.000 | 1.000 |
| Palette colors with ±12 RGB jitter | 240 | 26.054 | 7.529 | 2.167 |
| Cube midpoints on the blue axis | 180 | 37.106 | 15.450 | 4.483 |
| Equal-L* stress, fixed seed | 229 | 230.000 | 117.808 | 92.284 |

All three cascades returned the exhaustive index for 3,193 queries.
Both Python and C passed the 34 public Sharma fixtures at the
four-decimal tolerance. The independent C scan agreed on all 2,964
xterm indices across 711,360 comparisons, with maximum absolute score
difference 1.14e-13 ΔE. The stress suite uses the Python exhaustive oracle.

On uniform RGB, the joint cascade uses 38.041 adjusted-chroma
calculations, 18.303 joint-bound checks and 6.969 full scores per query,
versus 240 full scores in the exhaustive baseline. The RGB seed alone
chose the wrong winner on 854 of the 2,048 uniform queries. The worst
uniform query in the cascade retained 70 full evaluations. These counts
give headroom before paying for bounds, seeding, branches and vector
lane utilization.

## Falsifiers

- Reject the implementation if a bound overestimates beyond its certified
  enclosure or a returned index differs from the specified oracle.
  Exercise duplicates with a later seed, neutral endpoints, signed
  zero, hue wrap and pairs at or near the 180° branch.
- Reject a novelty claim if prior color-search work uses these same
  stage bounds. The innovation candidate is the cascade for the
  pair-dependent objective, with novelty still unestablished.
- Reject the performance case if bounds, branches or compaction erase
  the saved work versus cached-chroma, batched and native exhaustive
  scans, or if normal palette traffic permits an amortized LUT that
  already meets the deployment constraints.
- Treat equal-lightness palettes and poor seeds as stress cases. The
  probe already shows that lightness pruning can disappear entirely.
  Require recorded workload justification before generalizing uniformly
  sampled query results to terminal clients.

## Reproduce

From the repository root, run the commands below. The script uses Python
3, a C compiler, curl and shasum. It downloads the checksum-pinned public
Sharma development vectors and the commit-pinned C reference, selects the
documented Sharma convention, builds in a temporary directory and emits
JSON. The recorded run used Python 3.15.2 on macOS arm64. Final digits in
libm-dependent error fields may vary by platform. The run uses no timing
or holdout data.

```sh
sh new-study/gen1/color/reproduce.sh > /tmp/color-results.json
diff -u new-study/gen1/color/results.json /tmp/color-results.json
```
