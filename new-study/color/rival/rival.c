#include "rival.h"

#include <math.h>
#include <stdlib.h>
#if defined(__aarch64__)
#include <arm_neon.h>
#endif

typedef double Pair __attribute__((vector_size(16)));

enum { BLOCK = 16, CACHE_BITS = 11, CACHE_SIZE = 1 << CACHE_BITS };
static const double radians = 0x1.1df46a2529d39p-6;
static const double degrees = 0x1.ca5dc1a63c1f8p+5;

typedef struct {
    double l, a, b, chroma;
    uint8_t index;
} Color;

typedef struct {
    uint32_t key;
    uint8_t index;
} CacheEntry;

static Pair root(Pair x)
{
#if defined(__aarch64__)
    return (Pair)vsqrtq_f64((float64x2_t)x);
#else
    return (Pair){sqrt(x[0]), sqrt(x[1])};
#endif
}

static double lab_curve(double x)
{
    const double d = 6.0 / 29.0;
    return x > d*d*d ? pow(x, 1.0 / 3.0) : x / (3*d*d) + 4.0 / 29.0;
}

static Color to_lab(const uint8_t *rgb, const double *linear)
{
    double r = linear[rgb[0]], g = linear[rgb[1]], b = linear[rgb[2]];
    double x = lab_curve((.4124564*r + .3575761*g + .1804375*b) / .95047);
    double y = lab_curve(.2126729*r + .7151522*g + .0721750*b);
    double z = lab_curve((.0193339*r + .1191920*g + .9503041*b) / 1.08883);
    double a = 500*(x-y), blue = 200*(y-z);
    return (Color){116*y-16, a, blue, hypot(a, blue), 0};
}

static int light_order(const void *a, const void *b)
{
    const Color *p = a, *q = b;
    if (p->l < q->l) return -1;
    if (p->l > q->l) return 1;
    return (int)p->index - (int)q->index;
}

static double hue(double b, double a, double chroma)
{
    if (chroma == 0) return 0;
    double angle = atan2(b, a) * degrees;
    return angle < 0 ? angle + 360 : angle;
}

static Pair amplitude(Pair chroma)
{
    // Match Gen1's power operation, retaining full precision near hue branches.
    Pair power = {pow(chroma[0], 7.0), pow(chroma[1], 7.0)};
    return root(power / (power + 6103515625.0));
}

static Pair light_score(Color q, Color p0, Color p1)
{
    Pair l = {p0.l, p1.l};
    Pair centered = (q.l + l) * .5 - 50.0;
    Pair s = centered * centered;
    Pair normalized = (l - q.l) / (1.0 + .015*s/root(20.0 + s));
    return normalized * normalized;
}

static Pair full_score(Color q, Color p0, Color p1, Pair light)
{
    Pair raw = {p0.chroma, p1.chroma};
    Pair stretch = 1.0 + .5*(1.0 - amplitude((q.chroma + raw)*.5));
    Pair qa = q.a * stretch;
    Pair pa = (Pair){p0.a, p1.a} * stretch;
    Pair pb = {p0.b, p1.b};
    Pair cq = {hypot(qa[0], q.b), hypot(qa[1], q.b)};
    Pair cp = {hypot(pa[0], pb[0]), hypot(pa[1], pb[1])};
    Pair center = (cq + cp)*.5;
    Pair c = (cp - cq)/(1.0 + .045*center);
    Pair hue_scale = 2.0 * root(cq * cp);
    Pair rotation_amplitude = amplitude(center);
    Pair h, rotation;
    for (int lane = 0; lane < 2; ++lane) {
        double h1 = hue(q.b, qa[lane], cq[lane]);
        double h2 = hue(pb[lane], pa[lane], cp[lane]);
        double diff = h2-h1, mid = (h1+h2)*.5;
        if (cq[lane] == 0 || cp[lane] == 0) {
            diff = 0;
            mid = h1+h2;
        } else if (fabs(diff) > 180) {
            diff += diff > 0 ? -360 : 360;
            mid += mid < 180 ? 180 : -180;
        }
        double t = 1-.17*cos((mid-30)*radians)+.24*cos((2*mid)*radians)
                   +.32*cos((3*mid+6)*radians)-.20*cos((4*mid-63)*radians);
        h[lane] = hue_scale[lane]*sin((diff*.5)*radians)/(1+.015*center[lane]*t);
        double angle = (mid-275)/25;
        rotation[lane] = -2*rotation_amplitude[lane] *
                         sin((60*exp(-(angle*angle)))*radians);
    }
    return light + c*c + h*h + (rotation*c)*h;
}

static uint8_t nearest(Color q, const Color *palette, int k)
{
    int lo = 0, hi = k;
    while (lo < hi) {
        int mid = lo + (hi-lo)/2;
        if (palette[mid].l < q.l) lo = mid+1;
        else hi = mid;
    }

    int left = lo-1, right = lo;
    double best = INFINITY;
    uint8_t winner = UINT8_MAX;
    while (left >= 0 || right < k) {
        int ids[BLOCK], active[BLOCK], count = 0, kept = 0;
        double lights[BLOCK];
        // Take the nearest remaining lightness on either side of the split.
        while (count < BLOCK && (left >= 0 || right < k)) {
            if (right == k || (left >= 0 && q.l-palette[left].l <= palette[right].l-q.l))
                ids[count++] = left--;
            else
                ids[count++] = right++;
        }

        // S_L < 2 for RGB-derived L*. Later blocks only increase |delta L|.
        double delta = .5*(palette[ids[0]].l-q.l);
        double limit = best + 1e-9;
        if (delta*delta > limit) break;
        for (int j = 0; j < count; j += 2) {
            int second = j+1 < count ? j+1 : j;
            Pair light = light_score(q, palette[ids[j]], palette[ids[second]]);
            for (int lane = 0; lane < 2 && j+lane < count; ++lane) {
                if (light[lane] <= limit) {
                    active[kept] = ids[j+lane];
                    lights[kept++] = light[lane];
                }
            }
        }
        for (int j = 0; j < kept; j += 2) {
            int second = j+1 < kept ? j+1 : j;
            Color p0 = palette[active[j]], p1 = palette[active[second]];
            Pair score = full_score(q, p0, p1, (Pair){lights[j], lights[second]});
            uint8_t index[2] = {p0.index, p1.index};
            for (int lane = 0; lane < 2 && j+lane < kept; ++lane) {
                if (score[lane] < best || (score[lane] == best && index[lane] < winner)) {
                    best = score[lane];
                    winner = index[lane];
                }
            }
        }
    }
    return winner;
}

int rival(size_t n, const uint8_t *pixels, size_t k,
          const uint8_t *palette, uint8_t *out)
{
    if (n == 0) return 0;
    if (!pixels || !palette || !out || n > SIZE_MAX/3 || k == 0 || k > 256)
        return -1;

    double linear[256];
    for (int i = 0; i < 256; ++i) {
        double x = i / 255.0;
        linear[i] = x <= .04045 ? x/12.92 : pow((x+.055)/1.055, 2.4);
    }
    Color entries[256];
    for (size_t i = 0; i < k; ++i) {
        entries[i] = to_lab(palette+3*i, linear);
        entries[i].index = (uint8_t)i;
    }
    qsort(entries, k, sizeof entries[0], light_order);

    CacheEntry cache[CACHE_SIZE] = {0};
    for (size_t i = 0; i < n; ++i) {
        const uint8_t *rgb = pixels+3*i;
        uint32_t key = 1 + (((uint32_t)rgb[0] << 16) | ((uint32_t)rgb[1] << 8) | rgb[2]);
        uint32_t slot = (key * UINT32_C(2654435761)) >> (32-CACHE_BITS);
        CacheEntry *hit = &cache[slot];
        if (hit->key != key) {
            hit->index = nearest(to_lab(rgb, linear), entries, (int)k);
            hit->key = key;
        }
        out[i] = hit->index;
    }
    return 0;
}
