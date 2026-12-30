# Pixel Palette Match

Recolor an image with a palette you choose. Pixel Palette Match finds the closest palette color for each pixel using **CIEDE2000**, a standard formula that accounts for how people perceive color differences. It writes an indexed PNG, preserves your palette order, and gives the same input the same output. Use it for pixel art, limited-color previews, or comparing how an image looks with different palettes.

| Original | Matched to a 128-color palette |
|:---:|:---:|
| ![Original crop of Chelsea the cat](examples/chelsea.png) | ![The same crop remapped to the Cascade palette](examples/chelsea-mapped.png) |

The example uses Stefan van der Walt’s CC0 Chelsea photograph and colors from GIMP’s Cascade palette. [Credits and licenses](NOTICE.md)

## Try it

You need a C compiler, Make, Python 3.9 or later, and Pillow for PNG input and output. The native matcher was tested on macOS arm64.

```sh
git clone https://github.com/pranayD21/pixel-palette-match.git
cd pixel-palette-match
make
python3 -m venv .venv
. .venv/bin/activate
python -m pip install Pillow
python palette_match.py examples/chelsea.png examples/cascade.hex mapped.png
```

To use your own colors, supply a text file with one six-digit hex color per line. For example, this four-color palette takes the same image from dark navy to pale yellow.

```text
#172A46
#376D83
#83B5A1
#F6E9AE
```

Supply 2–256 colors and an opaque, 8-bit RGB PNG interpreted as sRGB. The matcher uses the earliest palette entry for ties. The output uses nearest-color mapping without dithering. The C implementation can also write palette indices directly into a caller-provided byte buffer. [Matcher source](new-study/color/angular/angular.c)

## What we measured

On one Apple M5 Max, Pixel Palette Match processed a held-out photograph and two pixel-art images in about **22 ms**, compared with **56 ms** for the fastest native competitor we tested. That competitor combined Michel Léonard’s published C implementation with pruning and caching. Across 41 paired timing blocks, the median speedup was **2.54×**, with a simultaneous one-sided 95% lower bound of **2.52×**. Every one of the **36,864 output indices** agreed with independent exhaustive search.

The timed operation began with decoded pixels and included building the palette for each image. The photograph dominated runtime. Our earlier solver was faster on the smallest sprite sheet. A separate test of the image-q PNG workflow, using its RGB conversion settings and the same decoder and encoder on both paths, produced byte-identical PNGs and a **12.07×** median speedup over eight repetitions. Hardware, repeated colors and palette reuse can change the ranking.

- [Research report and methods](new-study/color/RESULTS.md)
- [Independent audit](new-study/color/confirmation/audit.md) and [raw timing records](new-study/color/confirmation/evidence/blocks.jsonl)
- [Comparison with existing methods](new-study/color/verification/rivals.md)
- [Reproducible image fixtures](new-study/color/data/README.md)

## Verify the results

With the virtual environment active, run the PNG smoke test and replay the saved benchmark analysis.

```sh
make check
sh new-study/color/confirmation/build.sh
python3 -B new-study/color/confirmation/check.py
```

The replay checks five full output arrays against exhaustive search and recalculates the published comparisons from 984 timing records. Timings on your own machine are a separate experiment.

## Contributing and licensing

Bug reports and pull requests are welcome. For a color mismatch, include the pixel RGB value, the ordered palette, and the expected and observed indices. For performance comparisons, include the image dimensions, palette size, hardware and whether the timing includes palette setup.

Original code and documentation are available under the [MIT License](LICENSE). The included images, palettes and third-party reference code retain their [individual licenses](NOTICE.md).
