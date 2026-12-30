# Frozen angular ABI verification

Run `./run.sh` from this directory. The script links the frozen angular
entry point and the exhaustive CIEDE2000 oracle as separate translation
units. It checks exact output indices in an optimized build and repeats
the suite with AddressSanitizer and UndefinedBehaviorSanitizer. Set
`CC` to choose a compiler with both sanitizers. Build files are created
in this directory and removed on exit.

The suite checks empty and invalid calls, output bounds, uniform black
and white inputs and palettes, both palette size limits, first-index
tie order with duplicates, and alternating keys that share a direct
cache slot and a seed bin. Hand-checked fixtures also pin the oracle's
expected winners. The seeded sweep reuses the same pixel and palette
buffer addresses across 72 calls with changing palette contents and
sizes. Seed 294612 makes a failure reproducible by round and pixel index.

The suite performs no timing.
