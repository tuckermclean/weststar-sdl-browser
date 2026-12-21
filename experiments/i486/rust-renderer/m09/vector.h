/* M09: one allocation per vector. Dense during mutation, packed on publish.
 * The byte prefix is safe because >255 live properties always stay dense.
 * The payload starts at pointer alignment; byte metadata occupies whole
 * pointer slots. All CSS values keep the original ownership and precision.
 */
#ifndef M09_VECTOR_H
#define M09_VECTOR_H
typedef struct m09_vector {
    unsigned refs;
    unsigned short count;
    unsigned char sparse;
    unsigned char reserved;
    ns_css_value *data[];
} m09_vector;

enum { M09_GROUPS = (NS_CSS_PROP_COUNT + 7) / 8,
       M09_META_SLOTS = (2 * M09_GROUPS + sizeof(void *) - 1) / sizeof(void *) };

static inline unsigned m09_pop8(unsigned x)
{
    /* 486 does not implement POPCNT. A bounded, branchless byte rank. */
    x -= (x >> 1) & 0x55u;
    x = (x & 0x33u) + ((x >> 2) & 0x33u);
    return (x + (x >> 4)) & 0x0fu;
}

static inline ns_css_value *m09_vector_get(const m09_vector *v, unsigned prop)
{
    if (!v->sparse) return v->data[prop];
    const unsigned char *m = (const unsigned char *)v->data;
    unsigned group = prop >> 3, bit = 1u << (prop & 7);
    unsigned mask = m[group];
    if (!(mask & bit)) return NULL;
    return v->data[M09_META_SLOTS + m[M09_GROUPS + group] +
                   m09_pop8(mask & (bit - 1))];
}

static inline size_t m09_vector_bytes(const m09_vector *v)
{
    return sizeof(*v) + sizeof(void *) *
        (v->sparse ? M09_META_SLOTS + v->count : NS_CSS_PROP_COUNT);
}
#endif
