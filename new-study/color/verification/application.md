# Color application verification

## Frozen nearest-palette contract

The [native wrapper](../application/remap.py) reads a binary palette of 2–256 ordered RGB byte triples and requires a Pillow-decoded image in RGB mode. It passes contiguous RGB bytes to the selected native solver and writes a Pillow mode-P PNG using the returned byte indices and the supplied palette order. The wrapper checks the decoded mode and delegates format recognition to Pillow. The [readback check](../application/check.py) uses a 3×2 fixture with a duplicate palette entry and checks the emitted index sequence and decoded RGB, including selection of the first duplicate.

The [secondary PNG runner](../confirmation/application.py) asserts that every output index byte from angular, published, rival, indexed and prune equals the frozen reference on every held-out replay. This check covers 36,864 pixels across tiny-dungeon, Chelsea and pixel-platformer. The conversion variant has a separate comparison against decoded RGB from the opaque image-q CLI. RGB equality collapses duplicate palette slots, and the runner's zip-based RGB comparison assumes the same pixel count. The runner checks native indices against the frozen reference and compares only angular and the conversion variant against released RGB. [Saved secondary results](../confirmation/evidence/application.json) · [Frozen accuracy data](../confirmation/evidence/accuracy.json)

## Conversion and released matching

Gen1 uses the RGB-to-XYZ rows `(.4124564,.3575761,.1804375)`, `(.2126729,.7151522,.0721750)` and `(.0193339,.1191920,.9503041)`. Its Lab pivot uses a cube root above `(6/29)^3` and `t/(3*(6/29)^2) + 4/29` below or at that boundary. The runner's source substitution changes the rows to `(.4124,.3576,.1805)`, `(.2126,.7152,.0722)` and `(.0193,.1192,.9505)`, the pivot threshold to `0.008856`, and the lower branch to `7.787*t + 16/116`. Both conversions use the same inverse sRGB transfer function and D65 reference white `(.95047,1,1.08883)`. The release also clamps L* to zero after a negative-value check. The temporary C build carries over the angular solver's pruning, approximations, fallback and squared-score ordering. [Native conversion](../solver/prune.c) · [Angular solver](../angular/angular.c) · [Released workflow contract](../workflow/README.md)

An independent untimed check passed the raw fixture arrays to the five existing native libraries and a temporary angular build with the runner's substitutions. It compared their index bytes both to the saved reference and to the slot identities returned by image-q 4.0.0's `Palette.getNearestColor` with opaque points and CIEDE2000 scoring. All five frozen methods matched the frozen indices at every pixel. Their only released-slot difference was on Chelsea. The conversion variant matched every released slot and differed from the frozen indices at that same pixel. The separate saved PNG comparison reports the corresponding RGB mismatch counts.

| Held-out fixture | Pixels | Frozen angular vs. released RGB differences | Conversion variant vs. released RGB differences |
| --- | ---: | ---: | ---: |
| tiny-dungeon | 16,384 | 0 | 0 |
| Chelsea | 16,384 | 1 | 0 |
| pixel-platformer | 4,096 | 0 | 0 |

Chelsea's zero-based pixel 5798 at (38, 45) has input RGB (61, 52, 53). The Gen1 winner is slot 3, RGB (96, 92, 132). The released winner is slot 0, RGB (108, 88, 128). Exhaustive scoring over all 128 slots with image-q's Lab-input scorer reproduced the flip while varying only the conversion. With released Lab, slots 0 and 3 score 21.12970465 and 21.12993331 ΔE00. With Gen1 Lab, those scores are 21.12962255 and 21.12958959. The conversion change is sufficient to explain the observed flip. The saved development results also report two conversion-sensitive winners when comparing the complete pipelines. [Fixture manifest](../data/manifest.json) · [Development results](../workflow/results.json)

The released parity result covers the three opaque fixtures. Image-q ranks by the rounded square root of squared ΔE00 plus an alpha penalty and uses insertion order with strict improvement. Angular ranks native squared scores, resolves equal scores by original slot, and uses different floating-point operations and hue handling. Near a tie, distinct squared scores can round to the same square root. The opaque replay also leaves the optional transparent-black sentinel and browser converter behavior outside its tested contract. [Released CLI adapter](../workflow/remap.cjs)

## What the saved PNG measurements support

The native measurements cover warm-process calls to the same Pillow wrapper and indexed encoder. Each call includes palette read and validation, PNG open and decode, Python and ctypes buffer work, native solver setup and mapping, and PNG encoding and file output at compression level 6 with optimization disabled. Library loading, source-PNG and palette-JSON preparation, and result readback are outside the measured interval. The runner shuffles the method order within each round and drops the first round. Files are reused in a temporary directory, so the interval describes application calls with the operating system's normal buffering and caching.

By the saved sample medians, angular led the other frozen native methods on tiny-dungeon and Chelsea. Prune led on pixel-platformer. These are descriptive rankings for the secondary wrapper and fixtures. The saved run supplies no paired confidence analysis for those rankings or target-deployment latency estimate.

The image-q sample represents one fresh Node subprocess per fixture, including runtime and module startup, JSON palette handling, PNG decode, remapping and truecolor PNG encoding through pngjs. It uses a different input palette representation, pixel-buffer pipeline and output encoding. The comparison therefore describes two different invocation paths. It cannot attribute a difference to CIEDE2000 search, establish comparable warm-process or cold-CLI gains, or quantify latency in the PixMap browser converter. [Measurement code](../confirmation/application.py) · [Saved samples](../confirmation/evidence/application.json)

Verification used an untimed raw-array replay and left PNG readback and performance claims grounded in the existing artifacts.
