#include <math.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>

enum { MAX_PALETTE = 256, LEAF_SIZE = 8 };

typedef struct {
    uint64_t palette_conversions, query_conversions, tree_nodes, tree_entry_visits;
    uint64_t partition_tests, partition_swaps, cache_slots, cache_rehash_slots;
    uint64_t cache_probes, cache_hits, bound_checks, pruned_nodes, full_scores, outputs;
} Counts;

typedef struct {
    double v[3], chroma;
    size_t index;
} Color;

typedef struct {
    double low[3], high[3], max_chroma;
    size_t begin, end, left, right;
} Node;

typedef struct {
    Color entries[MAX_PALETTE];
    Node nodes[2 * MAX_PALETTE - 1];
    size_t used;
    Counts *counts;
} Tree;

static double linear(uint8_t channel)
{
    double x = channel / 255.0;
    return x <= .04045 ? x / 12.92 : pow((x + .055) / 1.055, 2.4);
}

static double lab_axis(double value)
{
    const double d = 6.0 / 29.0;
    return value > d*d*d ? pow(value, 1.0 / 3.0) : value / (3*d*d) + 4.0 / 29.0;
}

static Color lab(const uint8_t *rgb, size_t index)
{
    double r = linear(rgb[0]), g = linear(rgb[1]), b = linear(rgb[2]);
    double x = lab_axis((.4124564*r + .3575761*g + .1804375*b) / .95047);
    double y = lab_axis(.2126729*r + .7151522*g + .0721750*b);
    double z = lab_axis((.0193339*r + .1191920*g + .9503041*b) / 1.08883);
    double a = 500*(x-y), blue = 200*(y-z);
    return (Color){{116*y-16, a, blue}, hypot(a, blue), index};
}

static double square(double x) { return x*x; }

static double light_weight(double mean)
{
    double offset = square(mean - 50);
    return 1 + .015*offset/sqrt(20 + offset);
}

static double amplitude(double chroma)
{
    double power = pow(chroma, 7);
    return sqrt(power / (power + 6103515625.0));
}

static const double pi = 3.14159265358979323846;

static double hue(double a, double b, double chroma)
{
    if (chroma == 0)
        return 0;
    double h = atan2(b, a) * (180 / pi);
    if (h < 0)
        h += 360;
    return h == 360 ? 0 : h;
}

static double score(Color p, Color q)
{
    const double rad = pi / 180;
    double light = square((q.v[0] - p.v[0]) / light_weight((p.v[0] + q.v[0])/2));
    double stretch = 1 + .5*(1 - amplitude((p.chroma + q.chroma)/2));
    double a1 = p.v[1]*stretch, a2 = q.v[1]*stretch;
    double c1 = hypot(a1, p.v[2]), c2 = hypot(a2, q.v[2]);
    double center = (c1 + c2)/2;
    double c = (c2 - c1)/(1 + .045*center);
    double h1 = hue(a1, p.v[2], c1), h2 = hue(a2, q.v[2], c2);
    double diff = h2 - h1, mid = (h1 + h2)/2;
    if (c1 == 0 || c2 == 0) {
        diff = 0;
        mid = h1 + h2;
    } else if (fabs(diff) > 180) {
        diff += diff > 0 ? -360 : 360;
        mid += mid < 180 ? 180 : -180;
    }
    double t = 1 - .17*cos(rad*(mid-30)) + .24*cos(rad*2*mid)
                 + .32*cos(rad*(3*mid+6)) - .20*cos(rad*(4*mid-63));
    double h = 2*sqrt(c1*c2)*sin(rad*(diff/2))/(1 + .015*center*t);
    double rotation = -2*amplitude(center)*sin(rad*(60*exp(-square((mid-275)/25))));
    return light + c*c + h*h + rotation*c*h;
}

static size_t build(Tree *tree, size_t begin, size_t end)
{
    size_t id = tree->used++;
    Color *entries = tree->entries;
    Node *node = &tree->nodes[id];
    *node = (Node){.begin = begin, .end = end,
                   .max_chroma = entries[begin].chroma,
                   .low = {entries[begin].v[0], entries[begin].v[1], entries[begin].v[2]},
                   .high = {entries[begin].v[0], entries[begin].v[1], entries[begin].v[2]}};
    tree->counts->tree_nodes++;
    tree->counts->tree_entry_visits += end - begin;
    for (size_t i = begin + 1; i < end; ++i) {
        for (size_t axis = 0; axis < 3; ++axis) {
            node->low[axis] = fmin(node->low[axis], entries[i].v[axis]);
            node->high[axis] = fmax(node->high[axis], entries[i].v[axis]);
        }
        node->max_chroma = fmax(node->max_chroma, entries[i].chroma);
    }
    if (end - begin <= LEAF_SIZE)
        return id;

    size_t axis = 0;
    for (size_t j = 1; j < 3; ++j)
        if (node->high[j] - node->low[j] > node->high[axis] - node->low[axis])
            axis = j;
    double pivot = (node->low[axis] + node->high[axis])/2;
    size_t split = begin;
    tree->counts->partition_tests += end - begin;
    for (size_t i = begin; i < end; ++i) {
        if (entries[i].v[axis] < pivot) {
            if (i != split) {
                Color tmp = entries[i];
                entries[i] = entries[split];
                entries[split] = tmp;
                tree->counts->partition_swaps++;
            }
            ++split;
        }
    }
    if (split - begin < (end - begin)/4 || end - split < (end - begin)/4)
        split = begin + (end - begin)/2;
    node->left = build(tree, begin, split);
    node->right = build(tree, split, end);
    return id;
}

static double gap(double x, double low, double high)
{
    return fmax(0, fmax(low - x, x - high));
}

static double bound(const Node *node, Color query, Counts *counts)
{
    counts->bound_checks++;
    double l = query.v[0];
    double weight = fmax(light_weight((l + node->low[0])/2),
                         light_weight((l + node->high[0])/2));
    double light = square(gap(l, node->low[0], node->high[0]) / weight);
    double a = gap(query.v[1], node->low[1], node->high[1]);
    double b = gap(query.v[2], node->low[2], node->high[2]);
    double max_center = .75*(query.chroma + node->max_chroma);
    return light + .125*(a*a + b*b)/square(1 + .045*max_center);
}

typedef struct { double value; size_t index; } Winner;

static void scan(const Tree *tree, size_t begin, size_t end, Color query, Winner *best)
{
    tree->counts->full_scores += end - begin;
    for (size_t i = begin; i < end; ++i) {
        const Color *entry = &tree->entries[i];
        double value = score(query, *entry);
        if (value < best->value || (value == best->value && entry->index < best->index))
            *best = (Winner){value, entry->index};
    }
}

static void search(const Tree *tree, size_t id, double lower, Color query, Winner *best)
{
    if (lower > best->value + 1e-9) {
#ifdef INDEX_AUDIT
        const Node *skipped = &tree->nodes[id];
        for (size_t i = skipped->begin; i < skipped->end; ++i)
            if (!(score(query, tree->entries[i]) > best->value))
                abort();
#endif
        tree->counts->pruned_nodes++;
        return;
    }
    const Node *node = &tree->nodes[id];
    if (node->left == 0) {
        scan(tree, node->begin, node->end, query, best);
        return;
    }
    size_t left = node->left, right = node->right;
    double a = bound(&tree->nodes[left], query, tree->counts);
    double b = bound(&tree->nodes[right], query, tree->counts);
    if (a <= b) {
        search(tree, left, a, query, best);
        search(tree, right, b, query, best);
    } else {
        search(tree, right, b, query, best);
        search(tree, left, a, query, best);
    }
}

typedef struct {
    uint64_t *slots;
    size_t capacity, used;
} Cache;

static uint64_t *lookup(Cache cache, uint32_t key, Counts *counts)
{
    uint32_t hash = key * UINT32_C(0x9e3779b1);
    hash ^= hash >> 16;
    size_t mask = cache.capacity - 1;
    size_t pos = hash & mask;
    for (;;) {
        counts->cache_probes++;
        uint64_t *slot = &cache.slots[pos];
        if (*slot == 0 || (*slot >> 8) == key)
            return slot;
        pos = (pos + 1) & mask;
    }
}

static int grow(Cache *cache, Counts *counts)
{
    size_t capacity = cache->capacity ? 2*cache->capacity : 16;
    Cache next = {calloc(capacity, sizeof(uint64_t)), capacity, cache->used};
    if (next.slots == NULL)
        return -1;
    counts->cache_slots += capacity;
    counts->cache_rehash_slots += cache->capacity;
    for (size_t i = 0; i < cache->capacity; ++i) {
        uint64_t value = cache->slots[i];
        if (value)
            *lookup(next, (uint32_t)(value >> 8), counts) = value;
    }
    free(cache->slots);
    *cache = next;
    return 0;
}

static int run(size_t n, const uint8_t *pixels, size_t k, const uint8_t *palette,
               uint8_t *out, Counts *counts, int use_index)
{
    *counts = (Counts){0};
    if (n == 0)
        return 0;
    if (n > SIZE_MAX/3 || k == 0 || k > MAX_PALETTE || !pixels || !palette || !out)
        return -1;
    Tree tree;
    tree.used = 0;
    tree.counts = counts;
    for (size_t i = 0; i < k; ++i)
        tree.entries[i] = lab(palette + 3*i, i);
    counts->palette_conversions = k;

    Cache cache = {0};
    if (use_index) {
        build(&tree, 0, k);
        if (grow(&cache, counts) != 0)
            use_index = 0;
    }
    for (size_t i = 0; i < n; ++i) {
        const uint8_t *rgb = pixels + 3*i;
        uint64_t *slot = NULL;
        uint32_t key = 0;
        if (use_index) {
            key = 1 + ((uint32_t)rgb[0] << 16 | (uint32_t)rgb[1] << 8 | rgb[2]);
            slot = lookup(cache, key, counts);
            if (*slot) {
                counts->cache_hits++;
                out[i] = (uint8_t)*slot;
                continue;
            }
            if (cache.used == cache.capacity/2) {
                if (grow(&cache, counts) == 0)
                    slot = lookup(cache, key, counts);
                else
                    slot = NULL;
            }
        }
        Color query = lab(rgb, 0);
        counts->query_conversions++;
        Winner best = {INFINITY, 0};
        if (use_index)
            search(&tree, 0, 0, query, &best);
        else
            scan(&tree, 0, k, query, &best);
        if (slot) {
            *slot = ((uint64_t)key << 8) | best.index;
            cache.used++;
        }
        out[i] = (uint8_t)best.index;
    }
    free(cache.slots);
    counts->outputs = n;
    return 0;
}

int indexed(size_t n, const uint8_t *pixels, size_t k, const uint8_t *palette, uint8_t *out)
{
    Counts counts;
    return run(n, pixels, k, palette, out, &counts, 1);
}

int indexed_counted(size_t n, const uint8_t *pixels, size_t k, const uint8_t *palette,
                    uint8_t *out, Counts *counts)
{
    return run(n, pixels, k, palette, out, counts, 1);
}

int exhaustive_counted(size_t n, const uint8_t *pixels, size_t k, const uint8_t *palette,
                       uint8_t *out, Counts *counts)
{
    return run(n, pixels, k, palette, out, counts, 0);
}
