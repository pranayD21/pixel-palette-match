# Gen4 CIEDE2000 palette index

`indexed(n, pixels, k, palette, out)` takes packed 8-bit sRGB triples and
returns zero-based one-byte palette indices. It uses Gen1's D65 conversion,
Sharma hue convention, squared CIEDE2000 objective and lowest-index tie rule.
For a nonempty batch, valid palettes have 1–256 entries. An empty batch returns
success without reading its pointers. The index and query cache live for one
call. Exact in-place use with `out == pixels` is supported.

The tree splits along its widest Lab coordinate at the midpoint, with a
positional split when the midpoint yields a highly uneven partition. Each
leaf has at most eight entries. Search visits the lower-bound child first,
scores all entries in surviving leaves with the full formula, and prunes
only above the incumbent plus a numerical guard. A growing open-addressed
table memoizes the winner for each distinct RGB. Cache allocation failure
preserves the result by using exhaustive search if initialization fails and
skipping the new insertion if growth fails.

## Node bound

Write the squared score as `x² + y² + z² + Ryz`, where `x, y, z` are the
normalized lightness, chroma and hue differences. Since `|R| ≤ √3`, the
chroma–hue quadratic form is at least `(1 − √3/2)(y² + z²)`, which is at
least `(y² + z²)/8`.

For a node with raw maximum chroma `Cmax` and query raw chroma `Cq`, the
pair-adjusted mean chroma is at most `M = .75(Cq+Cmax)`. The common
adjustment multiplies both a coordinates by the same factor in `[1, 1.5]`.
Both the chroma and hue weights are at most `1+.045M`, since
`T ≤ 1.93` and `.015·1.93 < .045`. The sum of squared unnormalized
chroma and hue differences equals squared Euclidean distance between the
adjusted (a, b) vectors, including when either has zero chroma. This
distance is at least raw squared (a, b) distance, which is bounded below
by the sum of squared coordinate gaps from the query to the node box.
Thus the spatial term is that sum divided by `8(1+.045M)²`.

The lightness term uses the query-to-interval lightness gap and divides it
by the largest possible lightness weight. The weight increases with the
absolute distance of the mean lightness from 50, so the maximum occurs at
one of the interval endpoints. Squaring that quotient and adding the
spatial term gives a lower bound for every entry in the node. Strict
pruning preserves ties in real arithmetic. The implementation uses Gen1's
`1e-9` squared-score guard. This is an empirical binary64 safeguard.
Strict compiler flags and the development audit exercise the safeguard,
and portable floating-point certification remains open.

## Development results

The Python driver generates fresh fixtures with seed 413197 and checks
every distinct query per case against Gen1's **squared** Python score.
The native exhaustive comparison also checks every output byte, including
repeats. Across 21 cases, all 16,161 pixels matched, covering 7,902 distinct
query/palette combinations. The audit build additionally evaluates every
candidate from each pruned node against the incumbent at the pruning point.

| Development case | Unique / total pixels | Indexed scores | Unique exhaustive scores | Node bounds | Tree entry visits |
|---|---:|---:|---:|---:|---:|
| Xterm uniform | 3,071 / 3,072 | 195,904 | 737,040 | 138,454 | 1,603 |
| Xterm repeats | 48 / 8,192 | 3,072 | 11,520 | 2,250 | 1,603 |
| Clustered lightness | 768 / 768 | 71,173 | 196,608 | 40,588 | 1,744 |
| Narrow Lab palette | 768 / 768 | 128,866 | 196,608 | 48,170 | 1,712 |
| Xterm cold single query | 1 / 1 | 59 | 240 | 40 | 1,603 |

The uniform workload averages 63.79 full scores and 45.08 node bounds per
unique query. The flat Gen1 cascade reported 6.969 full scores on its own
uniform development fixture. The tree trades a weaker bound for fewer
bound checks than a per-entry scan. On one cold query, it builds the
entire tree to save 181 full scores. These operation counts leave the
performance comparison open.

`results.json` records work beginning at the ABI call, including palette
Lab/chroma conversions, tree nodes initialized, entries visited to build
boxes, partition tests and swaps, and all cache allocations and rehashing.
Each tree entry visit accounts for one entry's contribution to the three
coordinate intervals and maximum chroma. Each cache slot is eight bytes.
`cache_slots` is the sum of zero-initialized slot counts across allocations,
`cache_rehash_slots` counts old slots examined during growth, and
`cache_probes` counts table cells examined during lookups and reinsertions.
Each cache miss that reaches search contributes a query conversion.
The indexed and exhaustive columns count actual native calls;
`unique_exhaustive_scores` is the score count for an exhaustive scan that
evaluates each unique RGB once and excludes its cache overhead. These are
counts of operations at different granularities, with no common cost weight.

Run from the repository root with Python 3 and a C compiler. The audit's
extra scores are verification work and are excluded from the JSON counters.

```sh
python3 new-study/color/index/validate.py > /tmp/index-results.json
diff -u new-study/color/index/results.json /tmp/index-results.json
python3 new-study/color/index/validate.py --audit > /tmp/index-audit.json
diff -u new-study/color/index/results.json /tmp/index-audit.json
```
