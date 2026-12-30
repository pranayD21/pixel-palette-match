#ifndef COLOR_ORACLE_H
#define COLOR_ORACLE_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Packed RGB input, 1 <= k <= 256, and n output bytes. Output must
 * be disjoint from both inputs. Returns 0 on success or -1 on invalid
 * sizes or null pointers. For n == 0 only palette is required. */
int oracle(size_t n, const uint8_t *pixels, size_t k,
           const uint8_t *palette, uint8_t *out);

#ifdef __cplusplus
}
#endif
#endif
