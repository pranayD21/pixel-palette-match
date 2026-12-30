# Released arbitrary-palette remapping

## Evidence of a deployed workflow

PixMap.Fun's public source advertises a collaborative drawing canvas and ships an image converter for its canvas colors. The converter passes the selected distance calculator and remapping strategy to `quantizeImage`. Choosing **CIEDE2000** and **Nearest** constructs `distance.CIEDE2000` and `image.NearestColor` from image-q. The app's lockfile pins image-q 4.0.0. The project supplies an ordered RGB palette for each canvas. The converter skips the first `cli` reserved colors and inserts transparent black before the remaining opaque colors. Canvas 0 at the pinned revision has 32 entries and skips two. This is evidence of a shipped, selectable path. It does not measure how often people select that combination. [Project README](https://github.com/TimaPis/pixworld/tree/be1584c0234b93d59afd19e6f237c7e7f5784355) · [Converter](https://github.com/TimaPis/pixworld/blob/be1584c0234b93d59afd19e6f237c7e7f5784355/src/components/Converter.jsx#L115-L144) · [Remapper](https://github.com/TimaPis/pixworld/blob/be1584c0234b93d59afd19e6f237c7e7f5784355/src/utils/image.js#L151-L293) · [Lockfile](https://github.com/TimaPis/pixworld/blob/be1584c0234b93d59afd19e6f237c7e7f5784355/package-lock.json#L6923-L6931) · [Canvas definitions](https://github.com/TimaPis/pixworld/blob/be1584c0234b93d59afd19e6f237c7e7f5784355/src/canvases.json)

The library exposes the same nearest-color kernel for caller-supplied palettes via `applyPaletteSync`. Jimp documents CIEDE2000 and nearest remapping as selectable quantization options, with a palette learned from the input image. Fiery documents closest spot-to-CMYK matching with output-profile-dependent tables. Its matching documentation leaves the search metric, candidate enumeration, and tie semantics unspecified. These sources support distinct workflows and only the PixMap/image-q path is the comparator here. [image-q API](https://ibezkrovnyi.github.io/image-quantization/modules.html) · [Jimp quantize](https://jimp-dev.github.io/jimp/methods/quantize/) · [Fiery spot color matching](https://help.fiery.com/cws_hsij/7.0/en-us/GUID-FA078445-CD57-407A-963D-F5D636002F3C.html)

## Exact comparator contract

- Input is a nonempty, ordered palette of arbitrary RGB byte triples and one opaque 8-bit RGB PNG. The adapter interprets decoded bytes as sRGB without profile conversion or gamma adjustment. The app uses browser canvas-decoded pixels. The comparator reproduces the mapping stage given those pixels. It uses the same released image-q algorithm through the sync API, without app scaling, grids or browser scheduling.
- The default per-channel RGB(A) scaling is unity. RGB is clipped to [0,255], divided by 255, and inverse sRGB-companded at the 0.04045 threshold. The RGB-to-XYZ matrix rows are `(.4124,.3576,.1805)`, `(.2126,.7152,.0722)`, `(.0193,.1192,.9505)`. XYZ uses Y=1 scale with D65/2° white `(.95047,1,1.08883)`. The Lab pivot is cube root above 0.008856 and `7.787*t + 16/116` otherwise. L* is on the nominal 0–100 scale, a* and b* are unscaled signed Lab coordinates. The rounded matrix means even equal RGB channels can have small nonzero chroma.
- The released Lab method returns squared ΔE00 with unit parametric weights. It uses JavaScript Number arithmetic, atan2 wrapped to [0,2π) and a ≤π short-arc branch. At zero adjusted chroma product, hue difference is zero and mean hue is the sum of the two hues. For a separation above π, mean hue adds or subtracts 2π before halving according to whether the hue sum is below 2π. Gen1 uses a higher-precision RGB matrix, exact rational Lab pivot constants, and computes hue branches in degrees. Match semantics should be pinned at binary64 branch and tie boundaries.
- Palette search compares `sqrt(squared ΔE00 + ((25/255)*(A₂−A₁))²)`, in raw ΔE00 units when alpha is equal. This includes the square root before comparison. It does not use the normalized distance API. Insertion order and strict `<` give the first slot on equal computed scores. The library caches winners by packed RGBA on the palette. Use a fresh palette when changing the metric or palette. The CLI emits truecolor PNG, where duplicate entries are indistinguishable. The development check tests duplicate identity with `Palette.getNearestColor` separately.
- The default CLI palette has all entries opaque. `--transparent-black` prepends the app's sentinel, thereby shifting every opaque slot by one and allowing a transparent result even on opaque input. It writes RGBA PNG. The adapter copies bytes to a standalone typed array because image-q 4.0.0 reads the full backing buffer of the input view.

[Released CIEDE2000 source](https://unpkg.com/image-q@4.0.0/src/distance/ciede2000.ts) · [Distance scaling](https://unpkg.com/image-q@4.0.0/src/distance/distanceCalculator.ts) · [RGB to XYZ](https://unpkg.com/image-q@4.0.0/src/conversion/rgb2xyz.ts) · [XYZ to Lab](https://unpkg.com/image-q@4.0.0/src/conversion/xyz2lab.ts) · [Palette](https://unpkg.com/image-q@4.0.0/src/utils/palette.ts) · [Point container](https://unpkg.com/image-q@4.0.0/src/utils/pointContainer.ts)

## Reproduce

Run from this directory. Node 24.22.3 and Python 3.15.2 were used for the recorded run. The npm lockfile pins release tarballs and their integrity digests. The reproduction script verifies SHA-256 for each public development input. An example palette JSON is `[[0,0,0],[255,255,255],[220,30,50]]`.

```sh
npm ci --ignore-scripts
node remap.cjs input.png palette.json mapped.png
node remap.cjs input.png palette.json mapped-rgba.png --transparent-black
sh reproduce.sh > /tmp/color-workflow-results.json
diff -u results.json /tmp/color-workflow-results.json
```

The development check compares all pixels of Kodak `kodim23` to an exhaustive scan using the released Lab conversion and released score with cached Lab triplets. It checks both palette configurations and also checks the CLI's opaque PNG round trip. The public RGB query groups are the Gen1 seeded input families and a deterministic every-997th-pixel sample, starting at pixel 0. On these queries, the check also compares Gen1's exhaustive scoring on image-q Lab inputs, then compares the full Gen1 conversion and scoring pipeline. Index fields are zero-based input slots. For xterm, add 16 to get the terminal index. The 34 Sharma fixtures check Lab-input distances against the published four-decimal values. All inputs are development data. [Kodak suite](https://r0k.us/graphics/kodak/) · [Sharma fixtures](https://hajim.rochester.edu/ece/sites/gsharma/ciede2000/) · [XTerm palette](https://invisible-island.net/xterm/xterm.faq.html#xterm_256color)

## Development results

Each full-image run covered 393,216 pixels and 72,079 distinct RGB values. Both palettes matched the exhaustive native-score scan at every pixel, with and without the transparent sentinel. The sentinel won zero pixels in these four image runs and wins a separate opaque-black versus white-only CLI fixture. The duplicate fixture chose the first entry, and all 34 Sharma distances matched the published rounding.

On 6,118 RGB query/palette cases, Gen1 scoring agreed with image-q at every index when given image-q's Lab coordinates. Comparing complete pipelines exposed two conversion-sensitive winner changes.

| Palette | Input RGB | image-q slot | Gen1 slot |
| --- | --- | ---: | ---: |
| xterm extension | (60, 52, 39) | 220 (terminal 236) | 221 (terminal 237) |
| PixMap canvas 0, opaque entries | (163, 22, 232) | 26 | 29 |

For the xterm witness, image-q scores RGB grays 48 and 58 at 8.123355 and 8.123805 ΔE00. Gen1 scores them at 8.121929 and 8.121867. For the canvas witness, image-q scores (0, 0, 234) and (130, 0, 128) at 16.336421 and 16.337423. Gen1 scores them at 16.341482 and 16.337297. See [results.json](results.json) for the per-group denominators.

## What would justify a real impact claim

1. **Reachable workflow.** Integrate the candidate at the actual image-q remapping boundary in a named release or deployment. Gather opt-in usage counts or a maintainer trace of sessions selecting CIEDE2000 plus nearest, with image sizes, distinct RGB counts, palette sizes, and palette reuse. A published claim must name the setting and target population. A claim about adoption requires evidence of deployment and actual use.
2. **Exact behavior.** Freeze the released version, runtime, and palette contract including the sentinel if applicable. Require zero differing winner slots and zero differing decoded output pixels against the native reference on the evaluation corpus, including duplicates, nearly tied candidates and hue boundaries. For an unrestricted drop-in exactness claim, require a proof covering pruning under the pinned floating-point oracle or exhaustive validation covering the full claimed input domain. Treat supported alpha and any fallback as part of that contract.
3. **Competitive end-to-end gain.** Before measuring, preregister a representative evaluation workload and a minimum useful gain with the workflow owner. A concrete proposed gate is a paired bootstrap 95% lower confidence bound of at least 10% reduction in p95 end-to-end remap latency on the target runtime, with zero parity failures and peak memory within the deployment's predeclared bound. Count decode, setup, mapping, encoding, and any amortized setup according to the observed palette lifetime. Run with realistic cold and warm caches and publish both strata. Compare to image-q 4.0.0 with its built-in cache and to an optimized exhaustive scan with cached Lab/chroma plus a precomputed RGB LUT where reuse and memory make it viable. The 10% gate should apply against the fastest eligible baseline on the same deployment constraints. Report search-only measurements as diagnostics.
4. **Scope.** If the integrated workload does not meet the gate, report development parity and evaluation counts only. Spot-color impact needs a separately verified device/profile and measurement workflow. Terminal impact needs evidence from a terminal that actually uses this objective. This run contains no holdout evaluation or performance measurements.
