# Faster nearest-palette matching under CIEDE2000

## Abstract

A single-core C matcher converted three held-out RGB images to ordered palette indices in approximately 22 ms per suite on an Apple M5 Max. The fastest competing implementation took approximately 56 ms. Across 41 paired blocks the median speedup was 2.543×, with a simultaneous one-sided 95% lower bound of 2.519×. Every one of 36,864 indices agreed with an independent exhaustive implementation. A secondary Node experiment also produced byte-identical PNGs through the released image-q pipeline after matching its RGB conversion constants. The evidence supports faster per-image palette remapping for the measured corpus and machine. [Protocol](PROTOCOL.md) · [Independent audit](confirmation/audit.md) · [Figure](verification/figure/color_confirmation_speedup.pdf)

## Method

The input is a decoded opaque sRGB8 image and an ordered palette supplied at call time. For each pixel the output is the first palette index minimizing the squared Sharma CIEDE2000 score with unit weights in D65 Lab. Each call includes palette preparation, query conversion, search, caching and output writes. A different palette can be supplied on the next call. The use case is e.g. converting artwork to a canvas's allowed colors. This measures computation of a specified color difference. The study collected no human preference ratings. [Application evidence](workflow/README.md) · [Sharma, Wu and Dalal](https://hajim.rochester.edu/ece/sites/gsharma/ciede2000/)

The candidate caches exact RGB-key matches and uses the previous winner in a coarse RGB cell to seed a new search. It applies lower bounds on the lightness and chroma–hue terms before computing a full candidate score. For surviving pairs, the sum of unit chroma directions gives their hue bisector, and their signed chord gives the hue difference term. Harmonic recurrences evaluate the hue-weighting terms. A 32 KiB cubic table approximates the blue-region rotation term. Near antipodal hues and close score comparisons invoke the trigonometric formula. The native entry has an 82,400-byte stack frame and takes no per-call heap allocation. [C implementation](angular/angular.c) · [Hue approximation audit](verification/hue/README.md) · [Memory measurements](verification/memory/README.md)

Lightness pruning, lower-bound nearest-neighbor search and finite-domain palette lookup have published precedents. The measured contribution is the combination of pruning with an inexpensive hue calculation and guarded ranking. The strongest tested competitor uses Léonard’s public C pair kernel in a study-written adapter with a sorted-lightness bound and whole-image color memoization. An independent SIMD implementation and independently constructed search index also qualified. A source search found other released methods with different numeric contracts, fixed palettes or GPU execution. A fully vectorized, oracle-verified CPU implementation of all transcendental terms remains an open competitive benchmark. [Prior art](prior-art/README.md) · [Independent rival review](verification/rivals.md) · [Léonard source](https://github.com/michel-leonard/ciede2000-color-matching/blob/83cdecfecbca40e74caceb6b311a846ef0296f7a/ciede-2000.c)

## Experiment and results

The three confirmation images used distinct GIMP palettes with 64, 128 and 256 entries. Development used three different source images and palettes. The initial protocol calls the endpoint the complete real suite. The frozen runner operationalized that wording as all three held-out images. The reported endpoint excludes development images. Each block summed elapsed native call time across the three images per method. Fresh worker processes ran two warmups before measurement. Input loading, library loading and verification are recorded or performed outside the native call timer. Palette state was rebuilt on every call. Interleaved AB/BA timing, 41 blocks, and the twelfth smallest block ratio provided the simultaneous lower bound for 12 contrasts across suite, photo and art. Statistical coverage assumes suitably independent timing-block signs. It describes timing variability on this host. The images were purposively selected. [Frozen run configuration](confirmation/freeze.json) · [Corpus audit](verification/corpus.md) · [984 raw timing records](confirmation/evidence/blocks.jsonl)

| Comparator | Suite median speedup | Suite lower bound | Photo lower bound | Artwork lower bound |
|---|---:|---:|---:|---:|
| Adapted Léonard C kernel | 2.543× | 2.519× | 2.508× | 3.700× |
| Independent SIMD matcher | 3.908× | 3.817× | 3.828× | 2.457× |
| Independent indexed search | 3.264× | 3.226× | 3.219× | 4.039× |
| Earlier project pruning solver | 2.778× | 2.759× | 2.772× | 1.189× |

All four contrasts cleared the suite threshold of 2× and the stratum threshold of 1×. The Chelsea photograph accounted for approximately 99% of native suite time. On the 4,096-pixel Pixel Platformer image, the earlier pruning solver won, with a baseline-to-candidate ratio of 0.812×. Results are sensitive to repeated colors, palette size and the availability of palette-specific preprocessing. A separate ready-table control used a 16 MiB array populated for the queries present and processed the held-out images in 2–9 µs each. It excluded generation of a complete table for a new palette. [Numerical summary](confirmation/evidence/summary.json) · [Secondary controls](confirmation/evidence/controls.json)

The exhaustive oracle matched all 36,864 held-out and 32,768 stress indices. Repeats preserved input bytes and output order. A 70-digit check confirmed the winning slot at the smallest distinct-score gap sampled from each held-out image. On Chelsea the gap was about one millionth of a ΔE unit. An independent clean build reproduced all held-out indices, despite a different binary checksum. Adversarial tests covered ties, changing palettes, cache collisions and the full byte index range. Agreement is empirical. A binary64 error proof for every palette and every input remains open. [Accuracy records](confirmation/evidence/accuracy.json) · [Build replay](verification/build.md) · [Sanitizer and tie checks](verification/abi/README.md)

## Released application check

A separate replay replaced only the nearest-color step of a Node workflow using image-q 4.0.0. Both paths used the same PNG decoder, JSON palette, truecolor encoder and output-file writes. The native addon included RGBA conversion and reconstruction; each path built its palette anew. After one warmup, eight alternating-order suite repetitions gave a **12.07× median speedup**, with byte-identical output PNGs on every repetition. This secondary measurement combines algorithm and implementation-language effects. Its timings exclude Node startup, module loading and browser rendering. It has no preregistered confidence threshold.

The released application uses a different RGB-to-XYZ matrix and Lab pivot. With the frozen primary constants, one Chelsea pixel selected a different color. Substituting the released constants, while keeping the search algorithm unchanged, restored agreement. A separate independent replay checked individual palette slots. [Node replay](confirmation/released/run.py) · [Raw application pairs](confirmation/evidence/released.json) · [Conversion audit](verification/application.md)

## Reproduction

From the repository root, run the following on the original platform to verify archived scientific outputs and the timing reduction. The freeze binds the original binaries. On another compiler or host, use the clean-build procedure for output equivalence and identify any fresh timing run separately. The timing runner writes new evidence, so rerun it in a separate copy if preserving the archived samples.

```sh
sh new-study/color/confirmation/build.sh
python3 -B new-study/color/confirmation/check.py
```

To rerun the released application comparison, install the lockfile dependencies and use the Node installation's C headers.

```sh
npm ci --ignore-scripts --prefix new-study/color/workflow
uv run --no-project --python 3.13 --with pillow python -B new-study/color/confirmation/released/run.py
```

[Primary runner](confirmation/run.py) · [Fixture provenance and replay](data/README.md) · [Independent statistical reconstruction](confirmation/audit.md)
