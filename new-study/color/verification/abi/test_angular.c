#include "../../oracle/oracle.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Declare the frozen entry point and link both implementations separately. */
int angular(size_t n, const uint8_t *pixels, size_t k,
            const uint8_t *palette, uint8_t *out);

enum { MAX_PIXELS = 1024, GUARD = 16, PALETTE_BYTES = 3 * 256 };
static size_t calls, indices;
static uint32_t rng = UINT32_C(294612);

static void require(int condition, const char *name, const char *detail)
{
    if (!condition) {
        fprintf(stderr, "%s: %s\n", name, detail);
        exit(EXIT_FAILURE);
    }
}

static uint8_t random_byte(void)
{
    rng ^= rng << 13;
    rng ^= rng >> 17;
    rng ^= rng << 5;
    return (uint8_t)rng;
}

static void compare(const char *name, size_t n, const uint8_t *pixels,
                    size_t k, const uint8_t *palette, const uint8_t *known)
{
    uint8_t expected[MAX_PIXELS];
    uint8_t actual[MAX_PIXELS + 2 * GUARD];
    require(n <= MAX_PIXELS, name, "fixture exceeds output capacity");
    memset(actual, 0xa5, sizeof actual);
    require(oracle(n, pixels, k, palette, expected) == 0, name,
            "oracle rejected valid input");
    require(angular(n, pixels, k, palette, actual + GUARD) == 0, name,
            "angular rejected valid input");
    for (size_t i = 0; i < n; ++i) {
        if (known && expected[i] != known[i]) {
            fprintf(stderr, "%s: fixture index %zu expected %u, oracle returned %u\n",
                    name, i, (unsigned)known[i], (unsigned)expected[i]);
            exit(EXIT_FAILURE);
        }
        if (actual[GUARD + i] != expected[i]) {
            fprintf(stderr,
                    "%s: k=%zu, pixel %zu RGB=(%u,%u,%u), angular=%u, oracle=%u\n",
                    name, k, i, (unsigned)pixels[3*i], (unsigned)pixels[3*i+1],
                    (unsigned)pixels[3*i+2], (unsigned)actual[GUARD+i],
                    (unsigned)expected[i]);
            exit(EXIT_FAILURE);
        }
    }
    for (size_t i = 0; i < GUARD; ++i)
        require(actual[i] == 0xa5, name, "modified bytes before output");
    for (size_t i = GUARD + n; i < sizeof actual; ++i)
        require(actual[i] == 0xa5, name, "modified bytes after output");
    ++calls;
    indices += n;
}

static void invalid_inputs(void)
{
    const uint8_t pixels[3] = {0, 0, 0};
    const uint8_t palette[6] = {0, 0, 0, 255, 255, 255};
    uint8_t out = 0xa5;
    require(angular(0, NULL, 0, NULL, NULL) == 0, "empty input",
            "expected success before validating arguments");
    require(angular(0, pixels, 2, palette, &out) == 0, "empty input",
            "expected success with valid buffers");
    require(out == 0xa5, "empty input", "modified output for empty input");
    const struct {
        const char *name;
        size_t n, k;
        const uint8_t *pixels, *palette;
        uint8_t *out;
    } cases[] = {
        {"no entries", 1, 0, pixels, palette, &out},
        {"one entry", 1, 1, pixels, palette, &out},
        {"257 entries", 1, 257, pixels, palette, &out},
        {"null pixels", 1, 2, NULL, palette, &out},
        {"null palette", 1, 2, pixels, NULL, &out},
        {"null output", 1, 2, pixels, palette, NULL},
        {"pixel size overflow", SIZE_MAX / 3 + 1, 2, pixels, palette, &out},
    };
    for (size_t i = 0; i < sizeof cases / sizeof cases[0]; ++i) {
        require(angular(cases[i].n, cases[i].pixels, cases[i].k,
                        cases[i].palette, cases[i].out) == -1,
                cases[i].name, "expected -1");
        require(out == 0xa5, cases[i].name, "modified output on rejected input");
    }
}

static unsigned cache_slot(uint32_t rgb)
{
    return (rgb * UINT32_C(2654435761)) >> 18;
}

static void edge_cases(void)
{
    const uint8_t extremes[] = {0, 0, 0, 255, 255, 255, 0, 0, 0, 255, 255, 255};
    const uint8_t reversed[] = {255, 255, 255, 0, 0, 0};
    uint8_t palette[PALETTE_BYTES];
    uint8_t uniform[3 * 8] = {0};
    compare("all-black pixels", 8, uniform, 2, reversed,
            (uint8_t[]){1, 1, 1, 1, 1, 1, 1, 1});
    memset(uniform, 255, sizeof uniform);
    compare("all-white pixels", 8, uniform, 2, extremes,
            (uint8_t[]){1, 1, 1, 1, 1, 1, 1, 1});
    memset(palette, 0, sizeof palette);
    compare("all-black palette", 4, extremes, 256, palette, (uint8_t[]){0, 0, 0, 0});
    memset(palette, 255, sizeof palette);
    compare("all-white palette", 4, extremes, 256, palette, (uint8_t[]){0, 0, 0, 0});
    compare("white then black", 4, extremes, 2, reversed, (uint8_t[]){1, 0, 1, 0});
    compare("black then white", 4, extremes, 2, extremes, (uint8_t[]){0, 1, 0, 1});

    /* Black and (4,6,11) share a cache slot and a seed bin. */
    const uint8_t collision[] = {
        0, 0, 0, 0, 0, 0, 4, 6, 11, 4, 6, 11, 0, 0, 0, 4, 6, 11
    };
    require(cache_slot(0) == cache_slot(0x04060b), "collision fixture",
            "expected the same direct cache slot");
    compare("direct collision with repeats", 6, collision, 2, collision + 3,
            (uint8_t[]){0, 0, 1, 1, 0, 1});
    const uint8_t swapped[] = {4, 6, 11, 0, 0, 0};
    compare("direct collision with swapped winners", 6, collision, 2, swapped,
            (uint8_t[]){1, 1, 0, 0, 1, 0});

    /* The first pixel seeds index 255. The next pixel has tied entries
     * at 4 and 200 in the same seed bin and must choose index 4. */
    memcpy(palette + 3*4, collision, 3);
    memcpy(palette + 3*200, collision, 3);
    memcpy(palette + 3*255, swapped, 3);
    const uint8_t tie[] = {4, 6, 11, 0, 0, 0, 0, 0, 0, 4, 6, 11, 0, 0, 0};
    compare("first duplicate wins after index 255", 5, tie, 256, palette,
            (uint8_t[]){255, 4, 4, 255, 4});
    memset(palette + 3*4, 255, 3);
    memcpy(palette + 3*254, collision, 3);
    compare("first duplicate wins after moving earlier entry", 5, tie, 256, palette,
            (uint8_t[]){255, 200, 200, 255, 200});
}

static void changing_palettes(void)
{
    const size_t sizes[] = {2, 256, 3, 17, 64, 255};
    uint8_t pixels[3 * MAX_PIXELS];
    uint8_t palette[PALETTE_BYTES];
    for (size_t i = 0; i < sizeof pixels; ++i)
        pixels[i] = random_byte();
    const size_t size_count = sizeof sizes / sizeof sizes[0];
    for (unsigned round = 0; round < 72; ++round) {
        const size_t k = sizes[round % size_count];
        for (size_t i = 0; i < 3*k; ++i)
            palette[i] = random_byte();
        /* Keep query 0 stable and move its exact palette match on each call.
         * Reuse the palette address and preserve the random query tail. */
        const size_t match = (round / size_count + round) % 2 == 0 ? 0 : k - 1;
        memcpy(palette + 3*match, pixels, 3);
        memcpy(pixels + 3, pixels, 3);
        memcpy(pixels + 6, palette + 3*(k - 1 - match), 3);
        memcpy(pixels + sizeof pixels - 3, pixels, 3);

        char name[80];
        snprintf(name, sizeof name, "seed 294612, round %u (k=%zu)", round, k);
        compare(name, MAX_PIXELS, pixels, k, palette, NULL);
    }
}

int main(void)
{
    invalid_inputs();
    edge_cases();
    changing_palettes();
    printf("PASS: 9 ABI checks, %zu oracle comparisons across %zu valid calls "
           "(seed 294612)\n", indices, calls);
    return EXIT_SUCCESS;
}
