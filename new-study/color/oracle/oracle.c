#include "oracle.h"

#include <math.h>

static const double radians_per_degree = 0.017453292519943295769;

typedef struct {
    double lightness;
    double a;
    double b;
} Lab;

static double linear_channel(uint8_t byte)
{
    const double s = byte / 255.0;
    return s <= 0.04045 ? s / 12.92 : pow((s + 0.055) / 1.055, 2.4);
}

static double lab_response(double relative)
{
    const double d = 6.0 / 29.0;
    return relative > d*d*d ? pow(relative, 1.0 / 3.0)
                            : relative / (3.0*d*d) + 4.0 / 29.0;
}

static Lab rgb_to_lab(const uint8_t *rgb)
{
    const double r = linear_channel(rgb[0]);
    const double g = linear_channel(rgb[1]);
    const double b = linear_channel(rgb[2]);
    const double x = lab_response((0.4124564*r + 0.3575761*g + 0.1804375*b) / 0.95047);
    const double y = lab_response(0.2126729*r + 0.7151522*g + 0.0721750*b);
    const double z = lab_response((0.0193339*r + 0.1191920*g + 0.9503041*b) / 1.08883);
    return (Lab){116.0*y - 16.0, 500.0*(x-y), 200.0*(y-z)};
}

static double chroma_factor(double chroma)
{
    const double scaled = pow(chroma / 25.0, 7.0);
    return sqrt(scaled / (1.0 + scaled));
}

static double hue_degrees(double a, double b, double chroma)
{
    if (chroma == 0.0)
        return 0.0;
    const double angle = atan2(b, a) / radians_per_degree;
    return angle < 0.0 ? angle + 360.0 : angle;
}

static double distance_squared(Lab p, Lab q)
{
    const double raw_mean = (hypot(p.a, p.b) + hypot(q.a, q.b)) / 2.0;
    const double gain = 1.0 + 0.5 * (1.0 - chroma_factor(raw_mean));
    const double a1 = gain * p.a;
    const double a2 = gain * q.a;
    const double c1 = hypot(a1, p.b);
    const double c2 = hypot(a2, q.b);
    const double h1 = hue_degrees(a1, p.b, c1);
    const double h2 = hue_degrees(a2, q.b, c2);
    const double hue_sum = h1 + h2;
    double hue_delta = h2 - h1;
    double hue_mean = hue_sum / 2.0;
    if (c1 == 0.0 || c2 == 0.0) {
        hue_delta = 0.0;
        hue_mean = hue_sum;
    } else if (fabs(hue_delta) > 180.0) {
        hue_delta += hue_delta > 0.0 ? -360.0 : 360.0;
        hue_mean = (hue_sum + (hue_sum < 360.0 ? 360.0 : -360.0)) / 2.0;
    }

    const double t = 1.0 - 0.17*cos((hue_mean-30.0)*radians_per_degree)
        + 0.24*cos(2.0*hue_mean*radians_per_degree)
        + 0.32*cos((3.0*hue_mean+6.0)*radians_per_degree)
        - 0.20*cos((4.0*hue_mean-63.0)*radians_per_degree);
    const double l_offset = (p.lightness + q.lightness) / 2.0 - 50.0;
    const double l_sq = l_offset*l_offset;
    const double c_mean = (c1 + c2) / 2.0;
    const double theta = (hue_mean - 275.0) / 25.0;
    const double rotation = -2.0*chroma_factor(c_mean)
        * sin(60.0*exp(-theta*theta)*radians_per_degree);
    const double dl = (q.lightness - p.lightness) / (1.0 + 0.015*l_sq/sqrt(20.0+l_sq));
    const double dc = (c2 - c1) / (1.0 + 0.045*c_mean);
    const double dh = 2.0*sqrt(c1*c2)*sin(hue_delta*radians_per_degree/2.0)
        / (1.0 + 0.015*c_mean*t);
    return dl*dl + dc*dc + dh*dh + rotation*dc*dh;
}

int oracle(size_t n, const uint8_t *pixels, size_t k,
           const uint8_t *palette, uint8_t *out)
{
    if (k == 0 || k > 256 || !palette || n > SIZE_MAX / 3 ||
        (n != 0 && (!pixels || !out)))
        return -1;
    if (n == 0)
        return 0;

    Lab entries[256];
    for (size_t j = 0; j < k; ++j)
        entries[j] = rgb_to_lab(palette + 3*j);
    for (size_t i = 0; i < n; ++i) {
        const Lab pixel = rgb_to_lab(pixels + 3*i);
        double best_score = INFINITY;
        size_t best_index = 0;
        for (size_t j = 0; j < k; ++j) {
            const double score = distance_squared(pixel, entries[j]);
            if (score < best_score) {
                best_score = score;
                best_index = j;
            }
        }
        out[i] = (uint8_t)best_index;
    }
    return 0;
}

#ifdef ORACLE_VALIDATE
double oracle_test_lab_distance(double l1, double a1, double b1,
                                double l2, double a2, double b2)
{
    return sqrt(distance_squared((Lab){l1, a1, b1}, (Lab){l2, a2, b2}));
}
#endif
