/* M11 immutable shared empty collections: the parser detaches before writing.
 * Real nscore objects preserve the public len/data/element-size contract.
 * Each shared wrapper lives until process exit; selectors never own it. */
static GPtrArray *m11_empty_classes;
static GArray *m11_empty_class_lens, *m11_empty_attrs, *m11_empty_pseudos;

static ns_css_simple *
ns_css_simple_new(void)
{
    if (!m11_empty_classes) {
        m11_empty_classes = g_ptr_array_new_with_free_func(g_free);
        m11_empty_class_lens = g_array_new(FALSE, FALSE, sizeof(gsize));
        m11_empty_attrs = g_array_new(FALSE, FALSE, sizeof(ns_css_attr_pred));
        g_array_set_clear_func(m11_empty_attrs, ns_attr_pred_clear);
        m11_empty_pseudos = g_array_new(FALSE, FALSE, sizeof(ns_css_pseudo_pred));
        g_array_set_clear_func(m11_empty_pseudos, ns_pseudo_pred_clear);
    }
    ns_css_simple *s = g_new0(ns_css_simple, 1);
    s->classes = m11_empty_classes;
    s->class_lens = m11_empty_class_lens;
    s->attrs = m11_empty_attrs;
    s->pseudos = m11_empty_pseudos;
    M11_NEW(s);
    return s;
}

static void m11_ensure_classes(ns_css_simple *s)
{
    if (s->classes != m11_empty_classes) return;
    s->classes = g_ptr_array_new_with_free_func(g_free);
    s->class_lens = g_array_new(FALSE, FALSE, sizeof(gsize));
}

static void m11_ensure_attrs(ns_css_simple *s)
{
    if (s->attrs != m11_empty_attrs) return;
    s->attrs = g_array_new(FALSE, FALSE, sizeof(ns_css_attr_pred));
    g_array_set_clear_func(s->attrs, ns_attr_pred_clear);
}

static void m11_ensure_pseudos(ns_css_simple *s)
{
    if (s->pseudos != m11_empty_pseudos) return;
    s->pseudos = g_array_new(FALSE, FALSE, sizeof(ns_css_pseudo_pred));
    g_array_set_clear_func(s->pseudos, ns_pseudo_pred_clear);
}

static void
ns_css_simple_free(ns_css_simple *s)
{
    if (!s) return;
    M11_FREE(s);
    g_free(s->type);
    g_free(s->type_lower);
    g_free(s->namespace_uri);
    g_free(s->id);
    if(s->classes != m11_empty_classes) g_ptr_array_free(s->classes, TRUE);
    if(s->class_lens != m11_empty_class_lens) g_array_free(s->class_lens, TRUE);
    if(s->attrs != m11_empty_attrs) g_array_free(s->attrs, TRUE);
    if(s->pseudos != m11_empty_pseudos) g_array_free(s->pseudos, TRUE);
    if (s->matches_any)  g_ptr_array_free(s->matches_any, TRUE);
    if (s->matches_none) g_ptr_array_free(s->matches_none, TRUE);
    if (s->has_groups) g_ptr_array_free(s->has_groups, TRUE);
    g_free(s);
}
