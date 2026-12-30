#ifndef COLOR_RIVAL_H
#define COLOR_RIVAL_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* RGB triples in, one zero-based palette index per pixel out.
 * k is 1..256 for n > 0. n == 0 succeeds without inspecting any arguments.
 * Returns 0 on success and -1 for invalid lengths or null buffers.
 * out may equal pixels. Other partial overlap with pixels is unsupported.
 */
int rival(size_t n, const uint8_t *pixels, size_t k,
          const uint8_t *palette, uint8_t *out);

#ifdef __cplusplus
}
#endif

#endif
