#ifndef GEN4_COLOR_PRUNE_H
#define GEN4_COLOR_PRUNE_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Packed RGB input and ordered palette; output is n zero-based indices.
 * Returns 0 on success and -1 for an invalid size or required null pointer.
 * The palette pointer is required even for n == 0. Output and pixels must
 * not overlap. No pointers are retained. */
int prune(size_t n, const uint8_t *pixels, size_t k,
          const uint8_t *palette, uint8_t *out);

#ifdef __cplusplus
}
#endif

#endif
