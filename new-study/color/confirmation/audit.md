# Independent confirmation audit

The four measured native contrasts clear the numerical gate on the frozen suite. The closest suite challenger is `published`, a study adapter of a published CIEDE2000 implementation. Its median time was 56.243 ms against 22.137 ms for its paired `angular` runs, giving a median paired speedup of 2.543× and a simultaneous lower bound of 2.519×. The closest artwork challenger is `prune`, with a lower bound of 1.189×. It beats `angular` on Pixel Platformer (58.678 vs 72.432 µs median call time). `angular` has the lowest native median on Chelsea and Tiny Dungeon.

## Timing reduction

I read the raw JSONL directly without importing the benchmark or scorer. The 984 records contain exactly one sample per block, contrast, side and image, in the seeded order (41 blocks × 4 contrasts × 2 sides × 3 images). They contain 6,101 measured calls in total. Each sample records two warmups and at least 1 ms of accumulated measured call time. Process CPU divided by measurement-phase wall time ranges from 0.978 to 1.003. The journal records nanosecond units and names the clock in the worker source, with no clock-resolution measurement attached.

For each block and side I divided elapsed call time by call count and summed the image times within each group before taking the challenger-to-angular ratio. Entries below give median paired speedup / lower order statistic. For a family of four contrasts × three primary groups, the one-sided binomial tail budget is 0.05/12. With 41 ratios, the 12th smallest has tail probability 0.0021620, and the 13th has 0.0057539, so rank 12 is the largest admissible rank. All 24 pairs of values match the saved summary to rounding precision. Per-image order statistics are descriptive outside the primary family, with Chelsea duplicating the photo stratum.

| Challenger | Suite | Photo | Pixel art | Tiny Dungeon | Chelsea | Pixel Platformer |
|---|---:|---:|---:|---:|---:|---:|
| published | 2.5426 / 2.5188 | 2.5319 / 2.5078 | 3.7907 / 3.6997 | 2.5424 / 2.4982 | 2.5319 / 2.5078 | 5.7009 / 5.5196 |
| rival | 3.9075 / 3.8172 | 3.9201 / 3.8279 | 2.5298 / 2.4571 | 2.4625 / 2.3960 | 3.9201 / 3.8279 | 2.6447 / 2.5300 |
| indexed | 3.2636 / 3.2257 | 3.2562 / 3.2189 | 4.0912 / 4.0393 | 3.2473 / 3.2199 | 3.2562 / 3.2189 | 5.4160 / 5.3112 |
| prune | 2.7779 / 2.7589 | 2.7912 / 2.7723 | 1.2036 / 1.1888 | 1.4534 / 1.4377 | 2.7912 / 2.7723 | 0.8121 / 0.7937 |

## Integrity and correctness

All 25 SHA-256 pins in the freeze and all 32 local file hashes in the fixture manifest match. All five expected index-array hashes match the accuracy record. Every primary timing checksum and all 30 stress timing checksums match FNV-1a recomputed from the corresponding index array. Untimed calls through the pinned native libraries independently reproduced all 69,632 saved index bytes per method (36,864 held-out and 32,768 stress). There were zero mismatches across five methods against the replayed exhaustive oracle, with identical repeat outputs and no input mutation. The saved 70-digit control winners match the stored index at each selected minimum positive-gap pixel, including Chelsea at about 1.01e-6 ΔE. The selector skips equal scores. Those spot checks and the recorded development tie checks support empirical parity on the tested data.

## Claim scope

- The suite covers three sampled images on one macOS arm64 host. Chelsea is the only photo and accounts for about 99% of the suite's median call time. The binomial coverage assumes independent block signs under the median null. The replay verifies the seeded ordering, which balances AB/BA in adjacent blocks. Independence of timing outcomes is an assumption.
- The primary timings cover decoded RGB8 to index bytes with per-call palette setup. The `published` adapter qualifies on the tested fixtures. The separate released image-q CLI comparison reports one RGB pixel difference on Chelsea for the pinned `angular` build and zero for the conversion-adjusted variant on these three images. RGB comparison cannot establish index parity. Warm native PNG replays and single cold CLI calls support a descriptive application comparison. The evidence establishes the gate for the four timed native contrasts and leaves broader released-comparator coverage open.
- The prefilled 16 MiB lookup control measures only lookup on already-populated fixture colors. Its held-out medians are 2.22–8.13 µs, faster than the per-call methods. Table construction and full RGB8 coverage are outside that control. The multiprecision spot checks provide no universal floating-point certificate. Matching local hashes establishes consistency with the saved freeze, without independently dating it.
