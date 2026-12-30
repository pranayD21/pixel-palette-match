# Gen4 exhaustive color oracle

The C99 oracle independently implements the [Gen1 RGB conversion and score ordering](../../gen1/color/probe.py). It decodes sRGB, applies Gen1's decimal RGB-to-XYZ matrix, and converts to CIELAB with D65 white `(0.95047, 1, 1.08883)`. It applies these constants to gray as well as to chromatic RGB. The matrix's Y row sums to 1.0000001, so gray RGB can have small nonzero Lab chroma.

The score follows Sharma, Wu and Dalal's [CIEDE2000 implementation notes and supplementary data](https://hajim.rochester.edu/ece/sites/gsharma/ciede2000/) with unit parametric weights. It uses the zero-chroma branch, wraps signed hue differences whose magnitude exceeds 180°, and takes the arithmetic mean hue at 180° exactly. The scan evaluates every palette entry in order and minimizes the computed binary64 **squared** score. A strict comparison preserves the smallest index on equal computed scores, including duplicate RGB entries. Squared ordering follows Gen1 and avoids ties introduced by rounding a final square root. Last-bit scores and index decisions at floating-point boundaries can depend on the build's libm.

## C ABI

```c
int oracle(size_t n, const uint8_t *pixels, size_t k,
           const uint8_t *palette, uint8_t *out);
```

Inputs are contiguous packed RGB triplets in byte order R, G, B. The palette contains 1–256 entries inclusive. The caller provides `3*n` readable pixel bytes, `3*k` readable palette bytes, and `n` writable output bytes disjoint from both inputs. Output bytes are zero-based palette indices in pixel order. The function returns 0 on success and -1 for invalid sizes or required null pointers. For `n == 0`, a valid palette is required and no bytes are read or written. Buffer lengths and disjointness are caller preconditions.

From this directory, build the reference library with contraction and fast math disabled.

```sh
cc -std=c99 -O2 -ffp-contract=off -fno-fast-math -fPIC -shared oracle.c -lm -o oracle.so
```

## Check any candidate

Give the checker the reference library, the two raw RGB buffers sent to the candidate, and the candidate's raw index bytes. The checker requires exactly one byte per pixel and reports the first differing index at its zero-based pixel offset. Returning a later duplicate fails the check.

```sh
python3 check.py ./oracle.so pixels.rgb palette.rgb candidate.idx
```

## Reproduce validation

Install `mpmath==1.3.0` in the Python environment used for validation and run the following from this directory. The script downloads the checksum-pinned Sharma data and builds the test library in a temporary directory. Set `PYTHON` or `CC` to select an interpreter or compiler.

```sh
sh validate.sh
```

The validation-only Lab entry point checks all 34 [published Sharma pairs](https://hajim.rochester.edu/ece/sites/gsharma/ciede2000/dataNprograms/ciede2000testdata.txt) within half a unit of the reported fourth decimal place. The RGB cases compare native indices with a separate mpmath calculation at 60 and 100 decimal digits. It computes hue geometry with complex dot and cross products and an angular bisector, and independently evaluates the RGB conversion from Gen1's decimal constants. Development vectors cover duplicate winners, neutral endpoints and transfer-function knees, the 0° wrap, both sides of the 180° discontinuity, a nonzero near tie with a roughly 6.17e-6 ΔE gap, and output index 255. Precision agreement provides empirical validation for these decisions.
