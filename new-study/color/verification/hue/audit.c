#include "../../angular/angular.c"
#define Lab OracleLab
#include "../../oracle/oracle.c"
#undef Lab

#include <stdio.h>

typedef struct {
    uint8_t *bytes;
    size_t count;
} Colors;

static Colors read_rgb(const char *path)
{
    FILE *file = fopen(path, "rb");
    if (!file || fseek(file, 0, SEEK_END)) exit(1);
    long size = ftell(file);
    if (size <= 0 || size % 3 || fseek(file, 0, SEEK_SET)) exit(1);
    uint8_t *bytes = malloc((size_t)size);
    if (!bytes || fread(bytes, 1, (size_t)size, file) != (size_t)size) exit(1);
    if (fclose(file)) exit(1);
    return (Colors){bytes, (size_t)size / 3};
}

static void print_rgb(const uint8_t *rgb)
{
    printf("(%u,%u,%u)", rgb[0], rgb[1], rgb[2]);
}

typedef struct {
    double exact, approximate;
    size_t index;
} Score;

static int compare_scores(const void *lhs, const void *rhs)
{
    const Score *a = lhs, *b = rhs;
    if (a->exact < b->exact) return -1;
    if (a->exact > b->exact) return 1;
    return (a->index > b->index) - (a->index < b->index);
}

static void audit(const char *name, Colors pixels, Colors palette)
{
    double linear[256] = {0};
    Lab labs[256];
    OracleLab reference[256];
    for (size_t j = 0; j < palette.count; ++j) {
        labs[j] = to_lab(palette.bytes + 3*j, linear, (uint8_t)j);
        reference[j] = rgb_to_lab(palette.bytes + 3*j);
    }

    uint8_t *actual = malloc(pixels.count), *expected = malloc(pixels.count);
    if (!actual || !expected ||
        angular(pixels.count, pixels.bytes, palette.count, palette.bytes, actual) ||
        oracle(pixels.count, pixels.bytes, palette.count, palette.bytes, expected)) exit(1);
    size_t mismatches = 0, raw_mismatches = 0, achromatic = 0;
    size_t order_inversions = 0;
    size_t antipodal = 0, wrap = 0, table = 0, skipped = 0;
    size_t worst_i = 0, worst_j = 0, closest_i = 0;
    size_t closest_first = 0, closest_second = 0;
    double max_error = 0, max_precise_error = 0, min_gap = INFINITY;
    double min_len2 = INFINITY, min_wrap = INFINITY;

    for (size_t i = 0; i < pixels.count; ++i) {
        const uint8_t *rgb = pixels.bytes + 3*i;
        Lab p = to_lab(rgb, linear, 0);
        OracleLab ref = rgb_to_lab(rgb);
        double raw_best = INFINITY, best = INFINITY, runner = INFINITY;
        size_t raw_winner = 0, winner = 0, second = 0;
        Score scores[256];
        for (size_t j = 0; j < palette.count; ++j) {
            Chroma c = chroma_terms(&p, &labs[j]);
            double light = lightness_sq(&p, &labs[j]), amp = sqrt(amplitude_sq(c.mean));
            double candidate = algebraic(light, c, amp);
            double exact = distance_squared(ref, reference[j]);
            scores[j] = (Score){exact, candidate, j};
            double error = fabs(candidate - exact);
            if (error > max_error) {
                max_error = error;
                worst_i = i;
                worst_j = j;
            }
            max_precise_error = fmax(max_precise_error, fabs(full_sq(light, c, amp) - exact));

            if (candidate < raw_best) {
                raw_best = candidate;
                raw_winner = j;
            }
            if (exact < best) {
                runner = best;
                second = winner;
                best = exact;
                winner = j;
            } else if (exact < runner) {
                runner = exact;
                second = j;
            }

            if (c.c1 == 0 || c.c2 == 0) {
                ++achromatic;
                continue;
            }
            double hx = c.a1/c.c1 + c.a2/c.c2;
            double hy = c.b1/c.c1 + c.b2/c.c2;
            double len2 = square(hx) + square(hy);
            min_len2 = fmin(min_len2, len2);
            if (len2 < 1e-6) {
                ++antipodal;
                continue;
            }
            double sn = hy / sqrt(len2);
            if (hx > 0) min_wrap = fmin(min_wrap, fabs(sn));
            if (hx > 0 && fabs(sn) < 1e-7) ++wrap;
            else if (sn < 0 || hx < 0) ++table;
            else ++skipped;
        }
        qsort(scores, palette.count, sizeof(*scores), compare_scores);
        for (size_t j = 1; j < palette.count; ++j) {
            Score a = scores[j-1], b = scores[j];
            if (a.exact >= b.exact || a.approximate <= b.approximate) continue;
            if (order_inversions++ == 0) {
                uint8_t pair[6], selected, reference_selected;
                memcpy(pair, palette.bytes + 3*a.index, 3);
                memcpy(pair + 3, palette.bytes + 3*b.index, 3);
                if (angular(1, rgb, 2, pair, &selected) ||
                    oracle(1, rgb, 2, pair, &reference_selected)) exit(1);
                printf(" first raw inversion at offset %zu ", i);
                print_rgb(rgb);
                printf(" palette indices %zu,%zu exact %.17g %.17g raw %.17g %.17g API=%u oracle=%u\n",
                       a.index, b.index, a.exact, b.exact, a.approximate, b.approximate,
                       selected, reference_selected);
            }
        }
        if (winner != expected[i]) exit(1);
        if (actual[i] != winner) {
            ++mismatches;
            if (mismatches == 1) {
                printf(" first API mismatch at offset %zu ", i);
                print_rgb(rgb);
                printf(" expected=%zu actual=%u\n", winner, actual[i]);
            }
        }
        raw_mismatches += raw_winner != winner;
        if (runner - best < min_gap) {
            min_gap = runner - best;
            closest_i = i;
            closest_first = winner;
            closest_second = second;
        }
    }

    printf("%s pixels=%zu palette=%zu pairs=%zu API mismatches=%zu raw mismatches=%zu\n",
           name, pixels.count, palette.count, pixels.count * palette.count, mismatches, raw_mismatches);
    printf(" adjacent strict raw order inversions=%zu\n", order_inversions);
    printf(" branches achromatic=%zu antipodal=%zu wrap=%zu table=%zu skipped=%zu\n",
           achromatic, antipodal, wrap, table, skipped);
    printf(" min bisector length squared=%.12g min positive-cos |sin|=%.12g\n", min_len2, min_wrap);
    printf(" max squared score error=%.12g at offset %zu ", max_error, worst_i);
    print_rgb(pixels.bytes + 3*worst_i);
    printf(" palette[%zu]=", worst_j);
    print_rgb(palette.bytes + 3*worst_j);
    printf(" full_sq max error=%.12g\n", max_precise_error);
    printf(" min squared winner gap=%.12g at offset %zu indices %zu,%zu\n",
           min_gap, closest_i, closest_first, closest_second);
    free(actual);
    free(expected);
}

static void audit_table(void)
{
    double worst = 0, worst_x = 0;
    int worst_cell = 0;
    for (int cell = 0; cell < 1024; ++cell) {
        for (int step = 0; step <= 2048; ++step) {
            double t = step / 1024.0 - 1;
            double x = -1 + (2*cell + 1 + t)/1024;
            const double *r = rotations[cell];
            double approx = (r[3]*t+r[2])*t*t + r[1]*t+r[0];
            double expected = sin(acos(-1.0)/3 * exp(-square(acos(x)*57.29577951308232/25)));
            double error = fabs(approx - expected);
            if (error > worst) {
                worst = error;
                worst_x = x;
                worst_cell = cell;
            }
        }
    }
    printf("table probes=%d max abs error=%.12g at cell %d x=%.12g\n",
           1024 * 2049, worst, worst_cell, worst_x);
}

int main(int argc, char **argv)
{
    if (argc != 2) return 1;
    const char *const names[] = {"astronaut", "coffee", "tiny-town"};
    audit_table();
    for (size_t i = 0; i < sizeof(names)/sizeof(*names); ++i) {
        char path[4096];
        int len = snprintf(path, sizeof(path), "%s/%s.image.rgb", argv[1], names[i]);
        if (len < 0 || (size_t)len >= sizeof(path)) return 1;
        Colors pixels = read_rgb(path);
        for (size_t j = 0; j < sizeof(names)/sizeof(*names); ++j) {
            len = snprintf(path, sizeof(path), "%s/%s.palette.rgb", argv[1], names[j]);
            if (len < 0 || (size_t)len >= sizeof(path)) return 1;
            Colors palette = read_rgb(path);
            if (palette.count < 2 || palette.count > 256) return 1;
            char label[80];
            snprintf(label, sizeof(label), "%s image / %s palette", names[i], names[j]);
            audit(label, pixels, palette);
            free(palette.bytes);
        }
        free(pixels.bytes);
    }
    return 0;
}
