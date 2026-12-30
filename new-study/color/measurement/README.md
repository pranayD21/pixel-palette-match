# Gen4 paired RGB-to-palette measurement

Build the native worker from this directory and invoke the serial controller.
On Linux, add `-ldl` to the worker build if required by your libc.

```sh
cc -std=c11 -O3 -Wall -Wextra -Werror paired.c -o paired
python3 bench.py ./paired pixels.rgb palette.rgb oracle.u8 \
    ./candidate.so candidate \
    --rival exact ./rival.so rival 20261229 \
    --warmup 2 --min-wall-ns 1000000 > measurement.json
```

Repeat `--rival NAME LIBRARY SYMBOL ORDER_SEED` for each primary rival in
the same confidence family. Choose distinct seeds and fix the inputs,
warmup count, and minimum interval before comparing methods. The
configuration and confidence result apply to one image and palette.
A study-wide family spanning multiple workloads needs its own correction.

The input files are nonempty packed RGB8 pixels and an ordered palette of
1–256 packed RGB8 triplets. Generate `oracle.u8` independently before the
run. It contains exactly one zero-based expected palette index per pixel.
Each adapter exports:

```c
int symbol(size_t n, const uint8_t *pixels, size_t k,
           const uint8_t *palette, uint8_t *out);
```

The adapter must run on the calling thread, leave both inputs untouched,
write every output byte, and return zero on success. It must build all
workload-dependent palette and cache state inside each invocation and
discard that state before returning. In particular, neither library
initialization nor warmup may prepare reusable workload-dependent state.
The harness calls this ABI directly and sets common library thread limits.
Adapter code review is required to verify the threading and state-lifetime
contract.

## Timing and checks

- Each rival gets 41 paired samples per mode. Every consecutive two-pair
  group uses both AB and BA in seeded order, and the final pair is seeded
  independently. Cold and warm order is also randomized within each pair
  number. Workers run serially.
- A cold sample is the first invocation in a new process after loading the
  library and input files. This measures first use of the adapter. OS
  file caches and processor caches may already contain data.
- A warm sample starts in a new process too. It warms that adapter with
  the given number of verified full invocations, then repeats full
  invocations until the sum of the timed wall intervals reaches the
  minimum. Palette preparation and per-call cache creation are charged
  to the method in both modes.
- Each timed interval brackets the native call. The worker poisons each
  output byte with the complement of its own expected value before the
  interval, then verifies it and computes a full-output FNV-1a checksum
  after the interval. A nonzero return or any index mismatch aborts the
  comparison without publishing a successful report.
- Each A/B pair has a separate, identically measured copy-only floor.
  It copies the oracle bytes to the output buffer through the same timer
  and verification path. Use it to judge the scale of timer and output
  costs. The score uses the raw measured times. If any A or B sample
  has zero ticks, that comparison is unresolved and cannot pass the gate.

The JSON includes raw chronological samples, timed method wall nanoseconds,
call counts, checksums, wall and process CPU time for the whole measured
phase, warmup accounting, input and library load times, and elapsed time
for the worker subprocess. Phase times cover verification and loop overhead.
Worker elapsed time also covers process and controller subprocess overhead.
Darwin uses `CLOCK_UPTIME_RAW`; other POSIX hosts use `CLOCK_MONOTONIC`.
The artifact SHA-256 values cover the worker executable, harness sources,
libraries, inputs, and oracle indices. The controller checks the hashes
again after running. The log SHA-256 is over the UTF-8 serialization of the
`log` array using `json.dumps(log, sort_keys=True, separators=(",", ":"))`.

## Decision

Each pair contributes `(B wall / B calls) / (A wall / A calls)`.
The scorer uses exact fractions, reports the median and both half medians,
and picks the largest rank `r` with
`Pr[Binomial(41, 1/2) < r] <= 0.05 / m`, where `m` counts both modes for
every primary rival. The corresponding ordered ratio is the simultaneous
one-sided lower confidence bound. Every bound must reach 2×. The binomial
calculation assumes independent paired observations within each comparison.
Use the individual ratios and half medians to inspect drift or serial
dependence.

Run the stub-only tests with `python3 -m unittest discover -v`.
