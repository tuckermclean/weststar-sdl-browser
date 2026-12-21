static unsigned m03_live_shells, m03_peak_shells;
static unsigned m03_live_vectors, m03_peak_vectors, m03_links;
static unsigned m03_shares, m03_detaches, m03_vector_allocs;
static unsigned m09_freezes;
static size_t m09_live_bytes, m09_peak_bytes;

static void m09_charge(size_t bytes)
{
    m09_live_bytes += bytes;
    if (m09_live_bytes > m09_peak_bytes) m09_peak_bytes = m09_live_bytes;
}

static m09_vector *m03_values_new(void)
{
    m09_vector *v = g_malloc0(sizeof(*v) + NS_CSS_PROP_COUNT * sizeof(void *));
    v->refs = 1;
    m09_charge(m09_vector_bytes(v));
    ++m03_vector_allocs;
    ++m03_links;
    if (++m03_live_vectors > m03_peak_vectors)
        m03_peak_vectors = m03_live_vectors;
    return v;
}

static m09_vector *m03_values_share(m09_vector *v)
{
    ++v->refs;
    ++m03_links;
    ++m03_shares;
    return v;
}

static void m03_values_drop(m09_vector *v)
{
    --m03_links;
    if (--v->refs) return;
    unsigned n = v->sparse ? v->count : NS_CSS_PROP_COUNT;
    ns_css_value **slots = v->data + (v->sparse ? M09_META_SLOTS : 0);
    for (unsigned i = 0; i < n; ++i)
        if (slots[i]) ns_css_value_free(slots[i]);
    --m03_live_vectors;
    m09_live_bytes -= m09_vector_bytes(v);
    g_free(v);
}

/* Move ownership rather than duplicate references. Existing shared vectors
 * are immutable; leave dense fallback vectors dense if compaction costs more. */
static void m09_freeze_one(ns_style *s)
{
    m09_vector *v = s->vector;
    if (v->sparse || v->refs != 1) return;
    unsigned n = 0;
    for (unsigned i = 0; i < NS_CSS_PROP_COUNT; ++i) n += v->data[i] != NULL;
    if (n > 255 || n + M09_META_SLOTS >= NS_CSS_PROP_COUNT) return;
    m09_vector *p = g_malloc0(sizeof(*p) + (M09_META_SLOTS + n) * sizeof(void *));
    p->refs = 1; p->count = n; p->sparse = 1;
    m09_charge(m09_vector_bytes(p)); /* include simultaneous old/new storage */
    unsigned char *m = (unsigned char *)p->data;
    unsigned j = 0;
    for (unsigned g = 0; g < M09_GROUPS; ++g) {
        m[M09_GROUPS + g] = j;
        for (unsigned b = 0; b < 8; ++b) {
            unsigned i = g * 8 + b;
            if (i < NS_CSS_PROP_COUNT && v->data[i]) {
                m[g] |= 1u << b;
                p->data[M09_META_SLOTS + j++] = v->data[i];
            }
        }
    }
    m09_live_bytes -= m09_vector_bytes(v);
    g_free(v);
    s->vector = p;
    ++m09_freezes;
}

static void m09_freeze_tree(ns_style *s)
{
    if (!s) return;
    m09_freeze_one(s);
    ns_style *pseudo[] = {s->before,s->after,s->first_letter,s->first_line,
        s->placeholder,s->selection,s->marker,s->backdrop,
        s->file_selector_button,s->progress_value};
    for (unsigned i=0;i<sizeof(pseudo)/sizeof(pseudo[0]);++i)
        m09_freeze_tree(pseudo[i]);
}

/* Mutation needs private dense slots, even when the frozen vector has only
 * one shell. New value refs and the dropped old vector balance exactly. */
static void m03_values_detach(ns_style *s)
{
    m09_vector *old = s->vector;
    if (!old->sparse && old->refs == 1) return;
    s->vector = m03_values_new();
    for (unsigned i = 0; i < NS_CSS_PROP_COUNT; ++i) {
        ns_css_value *v = m09_vector_get(old,i);
        s->vector->data[i] = v;
        if (v) ++v->ref;
    }
    m03_values_drop(old);
    ++m03_detaches;
}

ns_css_value **m09_style_write_slot(ns_style *s, unsigned prop)
{
    m03_values_detach(s);
    return &s->vector->data[prop];
}

void m03_style_stats(const char *phase)
{
    fprintf(stderr, "M03_STYLE phase=%s shells=%u peak_shells=%u pooled=%d "
            "vectors=%u peak_vectors=%u links=%u shares=%u detaches=%u "
            "vector_allocs=%u shell_bytes=%zu vector_bytes=%zu props=%u "
            "vector_live_bytes=%zu vector_peak_bytes=%zu freezes=%u\n",
            phase, m03_live_shells, m03_peak_shells, g_style_pool_n,
            m03_live_vectors, m03_peak_vectors, m03_links, m03_shares,
            m03_detaches, m03_vector_allocs, sizeof(ns_style),
            sizeof(m09_vector)+NS_CSS_PROP_COUNT*sizeof(void *),
            (unsigned)NS_CSS_PROP_COUNT,m09_live_bytes,m09_peak_bytes,m09_freezes);
}
