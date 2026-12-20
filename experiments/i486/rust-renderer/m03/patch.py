#!/usr/bin/env python3
"""M03: share immutable property vectors, preserve per-node style identity.
Apply only to disposable W07e2/C02a sources. Every edit is anchor checked.
"""
from pathlib import Path
import shutil, sys

source, generated, out = map(Path, sys.argv[1:4])
out.mkdir(parents=True, exist_ok=True)
shutil.copytree(source, out/"src", dirs_exist_ok=True)
def rep(s,a,b,count=1):
    if s.count(a)!=count:
        raise RuntimeError(f"anchor count {s.count(a)} != {count}: {a[:120]}")
    return s.replace(a,b)
header=out/"src/css.h"
h=header.read_text()
h=rep(h,"    ns_css_value *values[NS_CSS_PROP_COUNT];",
      "    ns_css_value **values; /* M03: independently refcounted vector */")
header.write_text(h)
s=generated.read_text()
s=rep(s,"static GHashTable *ns_css_compute(ns_node *doc,",
      "static ns_style *ns_style_alloc(void);\nstatic GHashTable *ns_css_compute(ns_node *doc,")
s=rep(s,"ns_style *tmp = g_new0(ns_style, 1);","ns_style *tmp = ns_style_alloc();")
s=rep(s,"/* Allocates a zeroed style, reusing one from the free pool when available. */",r'''/*
 * The vector owns one ref per non-null value, regardless of the number of
 * style shells sharing the vector. A style shell owns all its own metadata,
 * pseudo-element shells and variable-map ref exactly as before.
 * This ABI is only for the single-threaded static worker.
 */
typedef struct {
    unsigned refs;
    ns_css_value *slots[NS_CSS_PROP_COUNT];
} m03_vector;

static unsigned m03_live_shells, m03_peak_shells;
static unsigned m03_live_vectors, m03_peak_vectors, m03_links;
static unsigned m03_shares, m03_detaches, m03_vector_allocs;

static m03_vector *m03_storage(ns_css_value **slots)
{
    return (m03_vector *)((char *)slots - offsetof(m03_vector, slots));
}

static ns_css_value **m03_values_new(void)
{
    m03_vector *v = g_new0(m03_vector, 1);
    v->refs = 1;
    ++m03_vector_allocs;
    ++m03_links;
    if (++m03_live_vectors > m03_peak_vectors)
        m03_peak_vectors = m03_live_vectors;
    return v->slots;
}

static ns_css_value **m03_values_share(ns_css_value **slots)
{
    ++m03_storage(slots)->refs;
    ++m03_links;
    ++m03_shares;
    return slots;
}

static void m03_values_drop(ns_css_value **slots)
{
    m03_vector *v = m03_storage(slots);
    --m03_links;
    if (--v->refs) return;
    for (int i = 0; i < NS_CSS_PROP_COUNT; ++i)
        if (slots[i]) ns_css_value_free(slots[i]);
    --m03_live_vectors;
    g_free(v);
}

/* Only mutations of a frozen vector need this. New cascade styles are private. */
static void m03_values_detach(ns_style *s)
{
    if (m03_storage(s->values)->refs == 1) return;
    ns_css_value **old = s->values;
    s->values = m03_values_new();
    for (int i = 0; i < NS_CSS_PROP_COUNT; ++i) {
        s->values[i] = old[i];
        if (old[i]) ++old[i]->ref;
    }
    m03_values_drop(old);
    ++m03_detaches;
}

void m03_style_stats(const char *phase)
{
    fprintf(stderr, "M03_STYLE phase=%s shells=%u peak_shells=%u pooled=%d "
            "vectors=%u peak_vectors=%u links=%u shares=%u detaches=%u "
            "vector_allocs=%u shell_bytes=%zu vector_bytes=%zu props=%u\n",
            phase, m03_live_shells, m03_peak_shells, g_style_pool_n,
            m03_live_vectors, m03_peak_vectors, m03_links, m03_shares,
            m03_detaches, m03_vector_allocs, sizeof(ns_style),
            sizeof(m03_vector), (unsigned)NS_CSS_PROP_COUNT);
}

/* Allocates a private style shell, reusing a pool entry if available. */''')
# css.c does not otherwise need stdio in every configuration.
s=rep(s,"#include <limits.h>","#include <limits.h>\n#include <stddef.h>\n#include <stdio.h>")
s=rep(s,r'''ns_style_alloc(void)
{
    if (g_style_pool_n > 0) {
        ns_style *s = g_style_pool[--g_style_pool_n];
        memset(s, 0, sizeof(*s));
        return s;
    }
    return g_new0(ns_style, 1);
}''',r'''m03_style_shell_alloc(void)
{
    if (++m03_live_shells > m03_peak_shells)
        m03_peak_shells = m03_live_shells;
    if (g_style_pool_n > 0) {
        ns_style *s = g_style_pool[--g_style_pool_n];
        memset(s, 0, sizeof(*s));
        return s;
    }
    return g_new0(ns_style, 1);
}

static ns_style *
ns_style_alloc(void)
{
    ns_style *s = m03_style_shell_alloc();
    s->values = m03_values_new();
    return s;
}''')
s=rep(s,r'''    for (int i = 0; i < NS_CSS_PROP_COUNT; i++)
        if (s->values[i]) ns_css_value_free(s->values[i]);
    ns_style_free(s->before);''',r'''    --m03_live_shells;
    m03_values_drop(s->values);
    s->values = NULL;
    ns_style_free(s->before);''')
s=rep(s,"    ns_style *c = ns_style_alloc();","    ns_style *c = m03_style_shell_alloc();")
s=rep(s,r'''    for (int i = 0; i < NS_CSS_PROP_COUNT; i++) {
        c->values[i] = s->values[i];
        if (c->values[i]) c->values[i]->ref++;
    }''',"    c->values = m03_values_share(s->values);")
# The only post-clone direct property-array mutation in the static cascade:
s=rep(s,"    ns_css_value_free(s->values[NS_CSS_DISPLAY]);",
      "    m03_values_detach(s);\n    ns_css_value_free(s->values[NS_CSS_DISPLAY]);",2)
# Public font scaling and the engine's typed value COW must detach first.
s=rep(s,r'''ns_css_value_cow(ns_style *out, int prop)
{
    ns_css_value *v = out->values[prop];''',r'''ns_css_value_cow(ns_style *out, int prop)
{
    m03_values_detach(out);
    ns_css_value *v = out->values[prop];''')
# Avoid allocating a 1 KiB vector for every cache hit. No code before the
# lookup reads the fresh style's values. Only a real cascade miss needs one.
s=rep(s,r'''        s = ns_style_alloc();
        g_incr_recomputed++;''',r'''        s = NULL;
        g_incr_recomputed++;''')
s=rep(s,"        if (memo_hit) {\n            ns_style_free(s);",
      "        if (memo_hit) {")
s=rep(s,"        } else if (shared) {\n            ns_style_free(s);",
      "        } else if (shared) {")
s=rep(s,"        } else {\n            s->share_id = ++g_style_share_next_id;",
      "        } else {\n            s = ns_style_alloc();\n            s->share_id = ++g_style_share_next_id;")
(out/"src/css.c").write_text(s)
