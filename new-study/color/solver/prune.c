#include "prune.h"

#include <math.h>
#include <stdlib.h>

typedef struct {
    double l, a, b, chroma;
    uint8_t index;
} Lab;

typedef struct {
    double a1, b1, a2, b2, c1, c2, mean, dc, chroma;
} Chroma;

typedef struct {
    double score;
    uint8_t index;
} Winner;

static double square(double x)
{
    return x * x;
}

static double lab_curve(double x)
{
    const double d = 6.0 / 29.0;
    return x > d * d * d ? pow(x, 1.0 / 3.0) : x / (3 * d * d) + 4.0 / 29.0;
}

static double linearize(uint8_t channel, double linear[256])
{
    double result = linear[channel];
    if (result == 0 && channel != 0) {
        const double value = channel / 255.0;
        result = value <= .04045 ? value / 12.92 : pow((value + .055) / 1.055, 2.4);
        linear[channel] = result;
    }
    return result;
}

static Lab to_lab(const uint8_t *rgb, double linear[256], uint8_t index)
{
    const double r = linearize(rgb[0], linear);
    const double g = linearize(rgb[1], linear);
    const double b = linearize(rgb[2], linear);
    const double x = lab_curve((.4124564*r + .3575761*g + .1804375*b) / .95047);
    const double y = lab_curve(.2126729*r + .7151522*g + .0721750*b);
    const double z = lab_curve((.0193339*r + .1191920*g + .9503041*b) / 1.08883);
    const double a = 500 * (x - y), lab_b = 200 * (y - z);
    return (Lab){116*y - 16, a, lab_b, sqrt(square(a) + square(lab_b)), index};
}

static double lightness_sq(const Lab *p, const Lab *q)
{
    const double center_sq = square((p->l + q->l) * .5 - 50);
    return square((q->l - p->l) / (1 + .015 * center_sq / sqrt(20 + center_sq)));
}

static double amplitude_sq(double c)
{
    const double c2 = c * c;
    const double power = square(c2 * c) * c;
    return power / (power + 6103515625.0); /* 25^7 */
}

static Chroma chroma_terms(const Lab *p, const Lab *q)
{
    const double stretch = 1 + .5 * (1 - sqrt(amplitude_sq((p->chroma + q->chroma) * .5)));
    const double a1 = p->a * stretch, a2 = q->a * stretch;
    const double c1 = sqrt(square(a1) + square(p->b));
    const double c2 = sqrt(square(a2) + square(q->b));
    const double mean = (c1 + c2) * .5;
    const double dc = c2 - c1;
    return (Chroma){a1, p->b, a2, q->b, c1, c2, mean, dc, dc / (1 + .045 * mean)};
}

static double hue(double a, double b, double c)
{
    if (c == 0)
        return 0;
    const double degrees = atan2(b, a) * 57.29577951308232;
    const double wrapped = degrees < 0 ? degrees + 360 : degrees;
    return wrapped == 360 ? 0 : wrapped;
}

static double full_sq(double light, Chroma c, double amp)
{
    const double radians = .017453292519943295;
    const double h1 = hue(c.a1, c.b1, c.c1), h2 = hue(c.a2, c.b2, c.c2);
    double diff = h2 - h1, mid = (h1 + h2) * .5;
    if (c.c1 == 0 || c.c2 == 0) {
        diff = 0;
        mid = h1 + h2;
    } else if (fabs(diff) > 180) {
        diff += diff > 0 ? -360 : 360;
        mid += mid < 180 ? 180 : -180;
    }
    const double t = 1 - .17*cos(radians*(mid - 30)) + .24*cos(radians*(2*mid))
                       + .32*cos(radians*(3*mid + 6)) - .20*cos(radians*(4*mid - 63));
    const double h = 2 * sqrt(c.c1 * c.c2) * sin(radians * (diff * .5))
                     / (1 + .015*c.mean*t);
    const double rotation = -2 * amp * sin(radians * (60 * exp(-square((mid - 275) / 25))));
    return light + square(c.chroma) + square(h) + rotation*c.chroma*h;
}

static void consider(Winner *best, double score, uint8_t index)
{
    if (score < best->score || (score == best->score && index < best->index))
        *best = (Winner){score, index};
}

#ifndef COLOR_EXHAUSTIVE
static int compare_lightness(const void *lhs, const void *rhs)
{
    const Lab *p = lhs, *q = rhs;
    if (p->l != q->l)
        return p->l < q->l ? -1 : 1;
    return (int)p->index - (int)q->index;
}

/* Squared Delta E guard for binary64 evaluation on the bounded sRGB domain.
 * Strict comparison keeps ties and borderline pairs in the search. */
static double cutoff(double incumbent)
{
    return incumbent + (1e-7 + 1e-10 * incumbent);
}

static void scan(const Lab *p, const Lab *palette, int start, int end,
                 int step, Winner *best)
{
    double limit = cutoff(best->score);
    for (int i = start; i != end; i += step) {
        const Lab *q = &palette[i];
        const double light = lightness_sq(p, q);
        /* For fixed p, this bound increases with distance from p->l
         * on either side, so the rest of this side can be skipped. */
        if (light > limit)
            break;

        const Chroma c = chroma_terms(p, q);
        const double amp_sq = amplitude_sq(c.mean);
        const double chroma_sq = square(c.chroma);
        if (light + (1 - .75 * amp_sq) * chroma_sq > limit)
            continue;

        const double amp = sqrt(amp_sq);
        const double chord_sq = square(c.a2 - c.a1) + square(c.b2 - c.b1);
        const double hue_sq = fmax(0, chord_sq - square(c.dc));
        const double joint = light + (1 - .86602540378443865 * amp)
                             * (chroma_sq + hue_sq / square(1 + .02895 * c.mean));
        if (joint > limit)
            continue;

        consider(best, full_sq(light, c, amp), q->index);
        limit = cutoff(best->score);
    }
}
#endif

static uint8_t match(const Lab *p, const Lab *palette, int k)
{
#ifdef COLOR_EXHAUSTIVE
    Winner best = {INFINITY, 0};
    for (int i = 0; i < k; ++i) {
        const Lab *q = &palette[i];
        const Chroma c = chroma_terms(p, q);
        consider(&best, full_sq(lightness_sq(p, q), c, sqrt(amplitude_sq(c.mean))), q->index);
    }
#else
    int low = 0, high = k;
    while (low < high) {
        const int mid = low + (high - low) / 2;
        if (palette[mid].l < p->l)
            low = mid + 1;
        else
            high = mid;
    }
    const int split = low;
    int seed = split;
    if (split == k || (split > 0 && lightness_sq(p, &palette[split - 1])
                                     <= lightness_sq(p, &palette[split])))
        seed = split - 1;

    const Lab *q = &palette[seed];
    const Chroma c = chroma_terms(p, q);
    Winner best = {full_sq(lightness_sq(p, q), c, sqrt(amplitude_sq(c.mean))), q->index};
    if (seed < split) {
        scan(p, palette, split, k, 1, &best);
        scan(p, palette, seed - 1, -1, -1, &best);
    } else {
        scan(p, palette, split - 1, -1, -1, &best);
        scan(p, palette, seed + 1, k, 1, &best);
    }
#endif
    return best.index;
}

int prune(size_t n, const uint8_t *pixels, size_t k, const uint8_t *palette, uint8_t *out)
{
    if (k < 2 || k > 256 || !palette || n > SIZE_MAX / 3 || (n && (!pixels || !out)))
        return -1;
    if (n == 0)
        return 0;

    double linear[256] = {0};
    Lab labs[256];
    for (size_t i = 0; i < k; ++i)
        labs[i] = to_lab(palette + 3*i, linear, (uint8_t)i);

#ifdef COLOR_EXHAUSTIVE
    for (size_t i = 0; i < n; ++i) {
        const Lab p = to_lab(pixels + 3*i, linear, 0);
        out[i] = match(&p, labs, (int)k);
    }
#else
    qsort(labs, k, sizeof(*labs), compare_lightness);
    if (n < 64) {
        for (size_t i = 0; i < n; ++i) {
            const Lab p = to_lab(pixels + 3*i, linear, 0);
            out[i] = match(&p, labs, (int)k);
        }
        return 0;
    }

    /* Each word holds its 24-bit RGB key and 8-bit winner. Black hashes
     * to slot zero; initialize that slot to white, which hashes elsewhere. */
    enum { CACHE_BITS = 12, CACHE_SIZE = 1 << CACHE_BITS };
    uint32_t cache[CACHE_SIZE] = {UINT32_C(0xffffff00)};
    for (size_t i = 0; i < n; ++i) {
        const uint8_t *rgb = pixels + 3*i;
        const uint32_t key = ((uint32_t)rgb[0] << 16) |
                             ((uint32_t)rgb[1] << 8) | rgb[2];
        const uint32_t slot = (key * UINT32_C(2654435761)) >> (32 - CACHE_BITS);
        uint32_t entry = cache[slot];
        if ((entry >> 8) != key) {
            const Lab p = to_lab(rgb, linear, 0);
            entry = (key << 8) | match(&p, labs, (int)k);
            cache[slot] = entry;
        }
        out[i] = (uint8_t)entry;
    }
#endif
    return 0;
}
