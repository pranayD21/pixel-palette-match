# Color corpus verification

I independently decoded the vendored PNGs, reconstructed the ordered palettes from the GIMP text files, counted exact RGB8 triplets in the fixture files, and checked the byte lengths and SHA-256 digests against the [manifest](../data/manifest.json). All eight image and palette pairs matched byte for byte. The manifest digest matches the [confirmation freeze](../confirmation/freeze.json), and the repository's read-only [replay](../data/replay.py) also passed.

## Split and fixture sizes

The table follows manifest order. Source dimensions are width × height before cropping and sampling. “Extra repeats” counts input pixels beyond the first occurrence of each exact RGB triplet. Preset rows are counted before deduplication.

| Split | Image (type) | Source size | Fixture size | Pixels | Unique image RGBs | Extra repeats | Ordered palette | Preset rows / unique RGBs | Fixture entries / unique RGBs |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|
| Development | Coffee (photo) | 600 × 400 | 128 × 128 | 16,384 | 11,662 | 4,722 | Muted | 78 / 78 | 64 / 64 |
| Development | Tiny Town (pixel art) | 918 × 515 | 128 × 128 | 16,384 | 245 | 16,139 | Topographic | 256 / 192 | 128 / 128 |
| Development | Astronaut (photo) | 512 × 512 | 64 × 64 | 4,096 | 3,435 | 661 | Plasma | 256 / 256 | 256 / 256 |
| Held-out | Tiny Dungeon (pixel art) | 918 × 515 | 128 × 128 | 16,384 | 172 | 16,212 | Royal | 256 / 219 | 64 / 64 |
| Held-out | Chelsea (photo) | 451 × 300 | 128 × 128 | 16,384 | 10,594 | 5,790 | Cascade | 256 / 130 | 128 / 128 |
| Held-out | Pixel Platformer (pixel art) | 918 × 515 | 64 × 64 | 4,096 | 65 | 4,031 | Named Colors | 448 / 405 | 256 / 256 |
| Stress | Repeated (synthetic) | — | 128 × 128 | 16,384 | 32 | 16,352 | Topographic | 256 / 192 | 128 / 128 |
| Stress | Unique (synthetic) | — | 128 × 128 | 16,384 | 16,384 | 0 | Topographic | 256 / 192 | 128 / 128 |

Each real split has 36,864 pixels and one palette each at 64, 128 and 256 entries. A 128 × 128 image occupies 49,152 bytes and a 64 × 64 image occupies 12,288 bytes. The three palette sizes occupy 192, 384 and 768 bytes. The real splits use distinct source image files and distinct complete palette sets. The [development pilot](../pilot/run.py) reads only development fixtures. The [confirmation runner](../confirmation/run.py) uses the three held-out jobs as its primary batch and includes the two stress jobs in correctness checks. The [protocol](../PROTOCOL.md) describes the primary batch as the complete frozen real suite, so that wording needs to be reconciled with the runner's three-job selection.

The [corpus README](../data/README.md) attributes the selection to the data owner and gives licensing, image type, dimensions and palette size as the criteria. The file assignments, freeze and runner filters are verifiable from the workspace. Whether the public held-out inputs informed any earlier tuning is a claim about study conduct beyond what those artifacts establish.

## Order and duplicate entries

The six source PNGs are fully opaque. Their fixture bytes match center-of-cell sampling from a centered square crop in row-major order, including expansion of indexed source pixels. This preserves selected RGB triplets exactly. The fixtures use the stored sample bytes without applying embedded ICC profiles or PNG gamma metadata.

For each preset, I kept the first occurrence of each RGB triplet, then selected element `floor((i + 0.5) × N / K)` for each zero-based output index `i`, where `N` is the deduplicated source length and `K` is the fixture palette size. Every output triplet matched the corresponding zero-based entry in the frozen palette bytes. Plasma preserves all 256 entries. Topographic, Royal, Cascade and Named Colors have 64, 37, 126 and 43 extra source rows respectively. The final palettes contain zero duplicate RGB entries.

Each real split has 448 distinct target RGBs. The splits share 45, leaving 851 distinct target RGBs across the six real palettes. The overlaps are Muted with Named Colors (43), Topographic with Named Colors (1), and Plasma with Cascade (1). The development images contain 15,301 distinct RGBs across their union and the held-out images contain 10,825, with 59 shared. Each real image shares zero exact RGBs with its own target palette.

The stress palettes are byte-identical to each other and to Tiny Town's Topographic palette. The repeated stress image cycles through the first 32 colors of the unique stress image. Their purpose is to isolate repeated-pixel behavior with the image dimensions and target palette held fixed.

## Public provenance and external validity

- Downloaded all pinned source URLs in the manifest. The three scikit-image PNGs and seven GIMP files, including the license text, match the vendored bytes and digests. All three Kenney ZIPs match their archive digests. Their named preview PNGs and license members also match the vendored bytes and digests. [Pinned source URLs and digests](../data/manifest.json)
- The scikit-image documentation credits Rachel Michetti for Coffee and Stefan van der Walt for Chelsea, both CC0, and NASA for the public-domain Astronaut portrait. Kenney supplies the three pixel-art samples under CC0. The palette files come from the pinned GIMP distribution and are accompanied by its GPL license text. [scikit-image data](https://scikit-image.org/docs/0.25.x/api/skimage.data.html) · [Tiny Town](https://kenney.nl/assets/tiny-town) · [Tiny Dungeon](https://kenney.nl/assets/tiny-dungeon) · [Pixel Platformer](https://kenney-assets.itch.io/pixel-platformer) · [GIMP presets](https://github.com/GNOME/gimp/tree/2681ca324f31a6dc3de400b754071ff1acf6c5ce/data/palettes) · [Vendored license text](../data/sources/GIMP-COPYING.txt)
- User-supplied target palettes are a real indexed-color workflow. The corpus exercises that input shape with public photographs and game art spanning 65 to 11,662 distinct input RGBs per real image. The preset order is retained after deduplication and size selection. The workflow correspondence is at the level of supplying a custom palette. GIMP also documents generated palettes, optional removal of unused colors and dithering. [GIMP indexed-color documentation](https://docs.gimp.org/2.10/en/gimp-image-convert-indexed.html)
- The held-out batch represents one photograph and two pixel-art previews from one publisher. All three photographs come through one sample collection, and all target palettes come from one preset collection. The fixtures use only two small square sizes, with the largest palettes always paired with the smaller images. Image type, palette size and unique-pixel count therefore vary together. Generalization to native-resolution imagery, other art sources, arbitrary palette orders, duplicate palette entries, image-derived palettes, exact palette hits, transparency, profile-managed inputs or dithered conversion remains untested by this corpus.
