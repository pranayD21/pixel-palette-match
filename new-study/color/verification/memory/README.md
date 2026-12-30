# Native palette matcher memory audit

The frozen Angular matcher reserves **82,400 bytes in its entry stack frame**, including 81,920 bytes of named work arrays. It makes no heap allocation per call. Its immutable rotation coefficients occupy **32,768 bytes** in the shared library. The separate fixed-palette lookup control requires **16,777,216 bytes per ordered palette** for a complete RGB8 index table supplied by the caller.

## Stack, static data, and file storage

Byte counts below use the arm64 macOS ABI. The stack frame column comes from stack-pointer decrements in the actual Mach-O prologues (`otool -tvV`). It excludes callees, the caller's buffers, and the harness. The named objects column accounts for the large source-level objects, including struct padding.

| Method | Main stack objects and bytes | Main frame bytes | Mach-O `__TEXT,__const` bytes | Library file bytes |
|---|---|---:|---:|---:|
| Angular | Linearization 2,048 + palette 10,240 + cache 65,536 + seeds 4,096 = 81,920 | 82,400 | 32,768 | 67,000 |
| Published | Linearization 2,048 + palette 10,240 = 12,288 | 12,544 | 0 | 34,072 |
| Rival | Linearization 2,048 + palette 10,240 + cache 16,384 = 28,672. Block scratch arrays add 256 source bytes plus a two-byte index temporary. | 29,888 | 0 | 33,848 |
| Indexed | Tree 55,224 + counters 112 + cache descriptor 24 = 55,360 | 55,648 across wrapper and worker | 16 | 33,928 |
| Prune | Linearization 2,048 + palette 10,240 + cache 16,384 = 28,672 on the held-out path | 28,816 | 0 | 33,912 |
| Oracle | Palette 6,144 | 6,480 | 0 | 33,768 |
| Immutable-palette lookup | RGB key and loop state | 0 | 0 | 33,896 |

Angular, Published, and Prune use 40-byte palette entries, as does Rival. The Oracle uses 24-byte entries. Indexed reserves 256 40-byte entries, 511 88-byte nodes, and 16 bytes for a counter and pointer inside its tree. Indexed's worker frame is 55,520 bytes and the entry wrapper is 128 bytes. Recursive build and search add 112 and 128 bytes per frame respectively, with depth logarithmic in palette length. Prune skips cache initialization for fewer than 64 pixels, while the frozen prologue reserves its full frame. The host's `qsort(3)` documents recursive stack use and zero allocation, relevant to Published, Rival, and Prune. Other helpers and system calls add their own frame costs.

`nm -nm` places Angular's local `_rotations` symbol at the start of its 32,768-byte `__TEXT,__const` section. The source initializer is 92,919 bytes of text for 1,024 rows of four binary64 coefficients. Section sizes come from `otool -l`. Scalar constants can also be encoded in instructions. Library file sizes include executable code, linkage and alignment overhead. The separate RGB8 lookup table has no compiled payload in `controls.so`. A raw table persisted to disk would require 16 MiB per palette before metadata.

## Per-call allocation

- **Angular, Rival, Prune, and Oracle** use fixed algorithm-owned scratch and request zero heap bytes per call. Angular's rotation coefficients can be shared across calls. Its palette, cache, and seeds are per-call.
- **Published** requests one zero-initialized array of 8-byte slots and frees it before return. Capacity is the smallest power of two at least `max(2, 2 × min(n, 2^24))`. Chelsea reserves 32,768 slots or **262,144 bytes**. The maximum request is 268,435,456 bytes.
- **Indexed** starts with 16 zero-initialized 8-byte slots and doubles before inserting a new distinct color into a half-full table. For Chelsea's 10,594 distinct RGB values, successful allocations use 12 capacities from 16 through 32,768. The final cache is 262,144 bytes, the peak simultaneously live payload is **393,216 bytes** during the last rehash, and cumulative requested payload is 524,160 bytes. Each rehash frees the previous cache and return frees the final cache. At full RGB8 coverage the same policy can request 268,435,456 bytes for the final cache and have 402,653,184 bytes live during the last rehash.
- **Immutable-palette lookup** allocates zero bytes during the lookup itself. The caller in this audit requests 16 MiB once and prefills entries from the saved Chelsea indices before the call, following the study control. This covers 10,594 of 16,777,216 keys. An exhaustive table requires supplying the remaining entries and rebuilding for changes to the ordered palette. Full construction costs and fully populated table RSS were outside the measurement.

Allocation sizes are successful source-derived payloads. Allocator metadata, page rounding, retained freed blocks, and loader memory can all affect process RSS. Normal matcher caller arrays account for `3n + 3k + n` bytes. The probe additionally holds an `n`-byte oracle array, for 82,304 bytes of common buffer payload on Chelsea.

## Single-call process RSS

One fresh native process per method used held-out **Chelsea** (16,384 pixels and 128 palette entries). Each process made one untimed call, with zero warmups and no timing instrumentation. All output bytes agreed with the saved oracle indices. The six primary and reference libraries were used as built and verified against the confirmation freeze. The existing companion `controls.so` is outside that freeze. Its binary and source hashes are recorded with the lookup result.

Values are KiB. Current resident size comes from Mach `task_info`, and peak is the process high-water mark from Darwin `getrusage`. Samples labeled “after” precede output verification, unload, and harness cleanup. The lookup row's pre-load sample includes the previously allocated and fixture-prefilled table.

| Method | Before load | Before call | After call | Peak before call | Peak after call |
|---|---:|---:|---:|---:|---:|
| Angular | 1,952 | 2,000 | 2,096 | 2,048 | 2,096 |
| Published | 1,952 | 2,000 | 2,256 | 2,048 | 2,256 |
| Rival | 1,952 | 2,000 | 2,016 | 2,048 | 2,048 |
| Indexed | 1,952 | 2,000 | 2,560 | 2,048 | 2,560 |
| Prune | 1,952 | 2,000 | 2,016 | 2,048 | 2,048 |
| Oracle | 1,952 | 2,000 | 2,000 | 2,048 | 2,048 |
| Immutable-palette lookup | 7,072 | 7,120 | 7,120 | 7,168 | 7,168 |

The lookup's pre-table RSS was 1,968 KiB. RSS rose by 5,104 KiB across table allocation and fixture prefill. Demand paging and the fixture's RGB distribution govern how much of the allocation is resident. The 16 KiB host page size, prior high-water marks, loader residency, and allocator behavior limit what the figures can say about individual objects. In particular, a zero change in the high-water mark only means the process did not exceed its earlier peak. These are single-process observations for one fixture.

## Evidence and reproduction

- [Frozen native matcher RSS](rss.json) and [immutable lookup RSS](lookup-rss.json)
- [Native RSS probe](rss.c) and [collector](collect.py)
- [Frozen manifest](../../confirmation/freeze.json), [lookup source](../../confirmation/controls.c), and [rotation initializer](../../angular/rotation.inc)

Run `python3 collect.py` for the six frozen methods or `python3 collect.py lookup` for the companion control from this directory on macOS. The collector checks the frozen hashes, fixture hashes, and saved oracle indices before measuring, then prints JSON. It compiles only the probe into a temporary directory under this audit directory.
