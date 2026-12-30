# Clean-source reproduction of the color candidate

A fresh build of the `angular` candidate reproduced all 36,864 archived held-out palette indices byte for byte. No timing or benchmark code ran.

## Build and dependencies

The temporary directory started empty. It received `angular/angular.c`, the checked-in `angular/rotation.inc` table, `solver/prune.c`, `solver/prune.h`, the fixture manifest, and the three held-out RGB8 image and palette pairs. The four source and table hashes and the manifest hash matched `confirmation/freeze.json`. Each image and palette hash matched `data/manifest.json`.

The candidate was built with the floating-point flags from `confirmation/build.sh`. Only the output path was changed.

```sh
cc -O3 -fno-fast-math -ffp-contract=off -std=c11 -shared angular/angular.c -o angular.so
```

The build ran on Apple Silicon (Darwin arm64, macOS 27.2.1 build 26B131) with Apple Clang 21.0.0 (`clang-2100.5.3.3`, target `arm64-apple-darwin27.2.0`) and macOS SDK 27.3. The `.so` was an arm64 Mach-O library linked to `/usr/lib/libSystem.B.dylib`. The replay used Python 3.15.2 standard-library `ctypes` and the checked-in RGB8 fixtures. It required no third-party Python packages, image decoding, or table regeneration. This reproduction covers the recorded macOS toolchain and architecture.

The rebuilt library SHA-256 was `e2520dd7ca2dc1fa51bd984a9b2fe91aa8ca73eb48d9917ab52379a73cbe8871`. The archived arm64 library SHA-256 was `ceff8976e1feca82ab657c498f1e280fb968ba14581363322cdb77217bf9e280`, which matched its freeze record. The library hashes differed.

## Held-out replay

An independent harness loaded the fresh library and called `angular(n, pixels, k, palette, out)` once per manifest entry with split `heldout`, preserving input order. Every call returned zero and preserved both input buffers. The harness wrote each emitted array to a temporary `.idx` file and compared it directly with the corresponding file under `confirmation/evidence/`. It also checked each archive file's length and SHA-256 against `confirmation/evidence/accuracy.json`.

| Fixture | Output bytes | Palette entries | Mismatched indices | Shared SHA-256 |
| --- | ---: | ---: | ---: | --- |
| tiny-dungeon | 16,384 | 64 | 0 | `625d3750d46560f3cfd0bdffe59c96eec53305bd7d00ab2c4a0a03bfd471e6dd` |
| chelsea | 16,384 | 128 | 0 | `a528f54b521d27acf6d036c9d97ff09dd39577de5b57a5ff3f2cb1ae9f6137aa` |
| pixel-platformer | 4,096 | 256 | 0 | `19f1665965a141617f635d6c70929475311f4b5cc4381f9c68bed2c14d80a18a` |

The expected arrays came from the archived exhaustive oracle run. The replay checked agreement with those arrays on the held-out split.
