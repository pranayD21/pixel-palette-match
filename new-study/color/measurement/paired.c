#if defined(__APPLE__)
#define _DARWIN_C_SOURCE
#else
#define _POSIX_C_SOURCE 200809L
#endif

#include <dlfcn.h>
#include <errno.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>

typedef int (*match_fn)(size_t, const uint8_t *, size_t, const uint8_t *, uint8_t *);

struct implementation {
    void *handle;
    match_fn match;
};

struct batch {
    size_t n, k;
    uint8_t *pixels, *palette, *expected, *out;
};

struct sample {
    uint64_t wall_ns, phase_wall_ns, phase_cpu_ns, calls, checksum;
};

static void fail(const char *message)
{
    fprintf(stderr, "%s\n", message);
    exit(EXIT_FAILURE);
}

static uint64_t integer(const char *text)
{
    if (!*text || text[strspn(text, "0123456789")])
        fail("Expected an unsigned decimal integer");
    errno = 0;
    uintmax_t value = strtoumax(text, NULL, 10);
    if (errno || value > UINT64_MAX)
        fail("Unsigned integer out of range");
    return (uint64_t)value;
}

static uint64_t clock_ns(clockid_t id)
{
    struct timespec now;
    if (clock_gettime(id, &now) != 0) {
        perror("clock_gettime");
        exit(EXIT_FAILURE);
    }
    return (uint64_t)now.tv_sec * UINT64_C(1000000000) + (uint64_t)now.tv_nsec;
}

static uint64_t wall_ns(void)
{
#if defined(__APPLE__)
    return clock_gettime_nsec_np(CLOCK_UPTIME_RAW);
#else
    return clock_ns(CLOCK_MONOTONIC);
#endif
}

static uint8_t *read_input(const char *path, size_t stride, size_t *n)
{
    FILE *file = fopen(path, "rb");
    if (!file) {
        perror(path);
        exit(EXIT_FAILURE);
    }
    struct stat info;
    if (fstat(fileno(file), &info) || !S_ISREG(info.st_mode) ||
        info.st_size <= 0 || (uintmax_t)info.st_size > SIZE_MAX ||
        (uintmax_t)info.st_size % stride) {
        fprintf(stderr, "%s: expected a nonempty regular file with complete records\n", path);
        exit(EXIT_FAILURE);
    }
    *n = (size_t)info.st_size / stride;
    uint8_t *data = malloc(*n * stride);
    if (!data)
        fail("Could not allocate input array");
    if (fread(data, stride, *n, file) != *n ||
        fgetc(file) != EOF || ferror(file)) {
        fprintf(stderr, "%s: input read failed or size changed\n", path);
        exit(EXIT_FAILURE);
    }
    if (fclose(file))
        fail("Could not close input file");
    return data;
}

static struct implementation open_library(const char *path, const char *name)
{
    struct implementation impl;
    impl.handle = dlopen(path, RTLD_NOW | RTLD_LOCAL);
    if (!impl.handle)
        fail(dlerror());
    dlerror();
    void *symbol = dlsym(impl.handle, name);
    const char *error = dlerror();
    if (error)
        fail(error);
    if (!symbol)
        fail("Match symbol has a null address");

    /* POSIX dlsym supports function addresses. Copy to avoid an ISO C cast. */
    _Static_assert(sizeof(impl.match) == sizeof(symbol), "dlsym pointer size");
    memcpy(&impl.match, &symbol, sizeof(symbol));
    return impl;
}

static uint64_t match_once(match_fn match, const struct batch *batch,
                           uint64_t *checksum)
{
    /* Poison each byte against its own expected value, including index 255. */
    for (size_t i = 0; i < batch->n; ++i)
        batch->out[i] = batch->expected[i] ^ 0xff;

    uint64_t start = wall_ns();
    int status = 0;
    if (match)
        status = match(batch->n, batch->pixels, batch->k, batch->palette, batch->out);
    else
        memcpy(batch->out, batch->expected, batch->n);
    uint64_t elapsed = wall_ns() - start;

    if (status) {
        fprintf(stderr, "Match function returned %d\n", status);
        exit(EXIT_FAILURE);
    }
    uint64_t hash = UINT64_C(14695981039346656037);
    for (size_t i = 0; i < batch->n; ++i) {
        uint8_t index = batch->out[i];
        if (index != batch->expected[i]) {
            fprintf(stderr, "index mismatch at pixel %zu: expected %u, got %u\n",
                    i, (unsigned)batch->expected[i], (unsigned)index);
            exit(EXIT_FAILURE);
        }
        hash = (hash ^ index) * UINT64_C(1099511628211);
    }
    *checksum = hash;
    return elapsed;
}

static struct sample measure(match_fn match, const struct batch *batch,
                             uint64_t calls, uint64_t minimum_ns)
{
    struct sample sample = {0};
    uint64_t cpu_start = clock_ns(CLOCK_PROCESS_CPUTIME_ID);
    uint64_t wall_start = wall_ns();
    while (sample.calls < calls || sample.wall_ns < minimum_ns) {
        uint64_t elapsed = match_once(match, batch, &sample.checksum);
        if (sample.wall_ns > UINT64_MAX - elapsed || sample.calls == UINT64_MAX)
            fail("Timing counter overflow");
        sample.wall_ns += elapsed;
        ++sample.calls;
    }
    sample.phase_wall_ns = wall_ns() - wall_start;
    sample.phase_cpu_ns = clock_ns(CLOCK_PROCESS_CPUTIME_ID) - cpu_start;
    return sample;
}

int main(int argc, char **argv)
{
    if (argc != 8)
        fail("Usage: paired LIB SYMBOL PIXELS.rgb PALETTE.rgb EXPECTED.u8 WARMUP MIN_WALL_NS (LIB=- for copy floor)");
    uint64_t warmup = integer(argv[6]);
    uint64_t minimum_ns = integer(argv[7]);
    if ((warmup == 0) != (minimum_ns == 0))
        fail("WARMUP and MIN_WALL_NS must both be zero (cold) or both positive (warm)");

    uint64_t start = wall_ns();
    struct batch batch;
    size_t expected_n;
    batch.pixels = read_input(argv[3], 3, &batch.n);
    batch.palette = read_input(argv[4], 3, &batch.k);
    batch.expected = read_input(argv[5], 1, &expected_n);
    if (batch.k > 256 || expected_n != batch.n)
        fail("Expected 1–256 palette colors and one oracle index per pixel");
    for (size_t i = 0; i < batch.n; ++i)
        if (batch.expected[i] >= batch.k)
            fail("Oracle index outside the palette");

    batch.out = malloc(batch.n);
    if (!batch.out)
        fail("Could not allocate output array");
    uint64_t input_wall_ns = wall_ns() - start;
    start = wall_ns();
    struct implementation impl = {0};
    if (strcmp(argv[1], "-") != 0)
        impl = open_library(argv[1], argv[2]);
    uint64_t load_wall_ns = wall_ns() - start;

    struct sample warm = {0};
    if (warmup)
        warm = measure(impl.match, &batch, warmup, 0);
    struct sample sample = measure(impl.match, &batch, 1, minimum_ns);

    if (impl.handle && dlclose(impl.handle))
        fail(dlerror());
    printf("{\"n\":%zu,\"k\":%zu,\"checksum\":\"%016" PRIx64 "\","
           "\"input_wall_ns\":%" PRIu64 ",\"load_wall_ns\":%" PRIu64 ","
           "\"warmup_calls\":%" PRIu64 ",\"warmup_method_wall_ns\":%" PRIu64 ","
           "\"warmup_wall_ns\":%" PRIu64 ",\"warmup_cpu_ns\":%" PRIu64 ","
           "\"calls\":%" PRIu64 ",\"wall_ns\":%" PRIu64 ","
           "\"phase_wall_ns\":%" PRIu64 ",\"phase_cpu_ns\":%" PRIu64 "}\n",
           batch.n, batch.k, sample.checksum, input_wall_ns, load_wall_ns,
           warm.calls, warm.wall_ns, warm.phase_wall_ns, warm.phase_cpu_ns,
           sample.calls, sample.wall_ns, sample.phase_wall_ns, sample.phase_cpu_ns);
    if (fflush(stdout) || ferror(stdout))
        fail("Could not write sample");

    free(batch.out);
    free(batch.expected);
    free(batch.palette);
    free(batch.pixels);
    return EXIT_SUCCESS;
}
