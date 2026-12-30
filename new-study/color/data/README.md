# Gen4 color remapping corpus

The split and palette assignments were fixed by the data owner before any Gen4 timing on these fixtures. The selection used source licensing, image type, dimensions and palette size. No remapper, distance kernel, solver result or timing entered the selection.

| Split | Image | Type | Size | Ordered target palette | Colors | Distinct image RGBs |
| --- | --- | --- | --- | --- | ---: | ---: |
| Dev | Coffee | Photograph | 128 × 128 | Muted | 64 | 11,662 |
| Dev | Tiny Town | Pixel art | 128 × 128 | Topographic | 128 | 245 |
| Dev | Astronaut | Photograph | 64 × 64 | Plasma | 256 | 3,435 |
| Held-out | Tiny Dungeon | Pixel art | 128 × 128 | Royal | 64 | 172 |
| Held-out | Chelsea | Photograph | 128 × 128 | Cascade | 128 | 10,594 |
| Held-out | Pixel Platformer | Pixel art | 64 × 64 | Named Colors | 256 | 65 |

Each split has 36,864 pixels and a ceiling of 4,194,304 pair evaluations per complete exhaustive pass before reuse of repeated pixels. The 256-entry fixtures use the small image size to bound the cost of 41 timing blocks. The development and held-out splits use disjoint source images and palette presets. The held-out split is public and intended to be excluded from tuning.

All six target palettes are independent of their source images. They are fixed selections from real GIMP presets, supplied as custom, ordered target palettes in the remapping workflow. Plasma is the intact preset. The other five are size-normalized subsets preserving source order and RGB values. Palette identity here is the entire color set, and individual RGB entries can recur across presets. The suite covers three photographs and three Kenney game-art samples. The art stratum shares one publisher. [GIMP custom-palette conversion](https://docs.gimp.org/2.10/en/gimp-image-convert-indexed.html)

## Formats and transformations

Use [manifest.json](manifest.json) as the workload index. Its paths are relative to this directory. For the six real workloads read the fixtures in manifest order within each split. Both input files are headerless, contiguous RGB8 triples. Image pixels are in row-major order, top to bottom and left to right. Palette triples are in target index order, starting at index zero. Dimensions, counts and SHA-256 digests are in the manifest.

For each source PNG, decode RGB samples directly, including palette expansion for indexed PNGs. The replay checks that all pixels are opaque. Take a centered square of side equal to the shorter source dimension, with the origin rounded down, then sample the center of each output grid cell with integer coordinates rounded down. This preserves each selected source RGB triplet exactly. Profile and gamma tags are left unapplied. The benchmark interprets stored bytes as sRGB input.

For each GIMP preset, extract numeric RGB rows and retain the first occurrence of each triplet. From the resulting ordered list of length N, take index floor((2i + 1)N / (2K)) for output index i and target length K. The rule preserves the source order and selects exactly K distinct entries.

The two synthetic controls in [stress](stress) are outside both real splits. They use the same 128 × 128 dimensions and identical 128-entry palette, with 32 versus 16,384 distinct image colors. The odd-multiplier permutation of 24-bit integers guarantees uniqueness over each period. The repeated image cycles through the first 32 colors of the unique image.

## Provenance and redistribution

- Coffee by Rachel Michetti and Chelsea by Stefan van der Walt are CC0. Astronaut is NASA's public-domain portrait of Eileen Collins. The exact redistributable PNG versions are vendored from a pinned scikit-image revision, with image-specific credits in the manifest. [scikit-image image metadata](https://scikit-image.org/docs/0.25.x/api/skimage.data.html)
- Kenney's Tiny Town 1.1, Tiny Dungeon and Pixel Platformer 1.2 sample PNGs are CC0. The asset author's original license files accompany the images. The manifest pins the mirror revision for the original distribution ZIPs, identifies the ZIP members and hashes both the archives and members. [Tiny Town](https://kenney.nl/assets/tiny-town) · [Tiny Dungeon](https://kenney-assets.itch.io/tiny-dungeon) · [Pixel Platformer](https://kenney-assets.itch.io/pixel-platformer)
- The GIMP palettes and derived palette RGB files are distributed under GPL-3.0-or-later with their original editable palette sources, the replay script and the license text. Topographic is credited to M. Davis in its source header. [GIMP palette source directory](https://github.com/GNOME/gimp/tree/2681ca324f31a6dc3de400b754071ff1acf6c5ce/data/palettes) · [License text](sources/GIMP-COPYING.txt)

## Replay

All exact source bytes required for offline replay are in [sources](sources). With Python 3 and Pillow 13.0.0, run from the repository root.

```sh
python3 new-study/color/data/replay.py
```

This checks source hashes, independently regenerates the RGB arrays, checks their hashes and verifies the frozen files. Add `--write` to restore the RGB files from the vendored inputs. No solver or network access is required.
