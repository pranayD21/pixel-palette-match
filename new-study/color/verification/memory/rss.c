/* Single-call native RSS probe for macOS. */
#include <dlfcn.h>
#include <inttypes.h>
#include <mach/mach.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>

#ifdef TABLE_CONTROL
typedef void (*matcher)(size_t, const uint8_t *, const uint8_t *, uint8_t *);
#else
typedef int (*matcher)(size_t, const uint8_t *, size_t, const uint8_t *, uint8_t *);
#endif

struct sample {
    uint64_t resident, peak;
};

static void fail(const char *message)
{
    fprintf(stderr, "%s\n", message);
    exit(EXIT_FAILURE);
}

static struct sample rss(void)
{
    mach_task_basic_info_data_t info;
    mach_msg_type_number_t count = MACH_TASK_BASIC_INFO_COUNT;
    struct rusage usage;
    if (task_info(mach_task_self(), MACH_TASK_BASIC_INFO,
                  (task_info_t)&info, &count) != KERN_SUCCESS ||
        getrusage(RUSAGE_SELF, &usage) != 0)
        fail("RSS query failed");
    return (struct sample){info.resident_size, (uint64_t)usage.ru_maxrss};
}

static void load_bytes(const char *path, uint8_t *buffer, size_t length)
{
    FILE *file = fopen(path, "rb");
    if (!file || fread(buffer, 1, length, file) != length ||
        fgetc(file) != EOF || ferror(file) || fclose(file))
        fail(path);
}

int main(int argc, char **argv)
{
    if (argc != 6)
        fail("Usage: rss LIB SYMBOL CHELSEA.rgb PALETTE.rgb EXPECTED.idx");

    enum { N = 16384, K = 128, PAYLOAD = 5 * N + 3 * K };
    uint8_t *bytes = malloc(PAYLOAD);
    if (!bytes)
        fail("Could not allocate harness buffers");
    uint8_t *palette = bytes + 3 * N;
    uint8_t *expected = palette + 3 * K;
    uint8_t *out = expected + N;
    load_bytes(argv[3], bytes, 3 * N);
    load_bytes(argv[4], palette, 3 * K);
    load_bytes(argv[5], expected, N);
    for (size_t i = 0; i < N; ++i)
        out[i] = expected[i] ^ UINT8_MAX;

#ifdef TABLE_CONTROL
    struct sample before_table = rss();
    enum { TABLE_BYTES = 1 << 24 };
    uint8_t *table = calloc(TABLE_BYTES, 1);
    if (!table)
        fail("Could not allocate lookup table");
    for (size_t i = 0; i < N; ++i) {
        unsigned key = ((unsigned)bytes[3 * i] << 16) |
                       ((unsigned)bytes[3 * i + 1] << 8) | bytes[3 * i + 2];
        table[key] = expected[i];
    }
#endif
    struct sample baseline = rss();
    void *library = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL);
    if (!library)
        fail(dlerror());
    void *symbol = dlsym(library, argv[2]);
    if (!symbol)
        fail("Could not resolve match symbol");

    matcher match;
    _Static_assert(sizeof(match) == sizeof(symbol), "POSIX function pointer size");
    memcpy(&match, &symbol, sizeof(match));

    struct sample before = rss();
#ifdef TABLE_CONTROL
    match(N, bytes, table, out);
    int result = 0;
#else
    int result = match(N, bytes, K, palette, out);
#endif
    struct sample after = rss();
    if (result || memcmp(out, expected, N))
        fail("Matcher failed or returned indices different from the frozen oracle");

#ifdef TABLE_CONTROL
    printf("{\"before_table_rss_bytes\":%" PRIu64 ",\"table_bytes\":%u,",
           before_table.resident, (unsigned)TABLE_BYTES);
#else
    printf("{");
#endif
    printf("\"calls\":1,\"oracle_agreement\":true,"
           "\"before_load_rss_bytes\":%" PRIu64 ",\"before_call_rss_bytes\":%" PRIu64 ","
           "\"after_call_rss_bytes\":%" PRIu64 ",\"before_call_peak_rss_bytes\":%" PRIu64 ","
           "\"after_call_peak_rss_bytes\":%" PRIu64 "}\n",
           baseline.resident, before.resident, after.resident, before.peak, after.peak);
#ifdef TABLE_CONTROL
    free(table);
#endif
    free(bytes);
    return dlclose(library) ? EXIT_FAILURE : EXIT_SUCCESS;
}
