/* Local background changes can be bounded before and after relayout.
 * Other rules still use the reference painter, with pixel comparison
 * during packing so only the resulting damage is uploaded. */
static gboolean
m41_local_background_rule(const ns_css_stylesheet *sheet, ns_css_rule *rule)
{
    if (rule->scopes && rule->scopes->len) return FALSE;
    for (guint i = 0; i < rule->selectors->len; i++) {
        const ns_css_selector *selector = g_ptr_array_index(rule->selectors, i);
        if (selector->compounds->len != 1 || selector->pseudo_element != NS_CSS_PE_NONE)
            return FALSE;
        const ns_css_simple *simple = g_ptr_array_index(selector->compounds, 0);
        if (simple->matches_any || simple->matches_none || simple->has_groups)
            return FALSE;
        for (guint j = 0; j < simple->pseudos->len; j++)
            if (g_array_index(simple->pseudos, ns_css_pseudo_pred, j).of_group)
                return FALSE;
    }
    m41_materialize_rule(sheet, rule);
    if ((rule->vars && g_hash_table_size(rule->vars)) ||
        (rule->pending && rule->pending->len))
        return FALSE;
    for (guint i = 0; rule->decls && i < rule->decls->len; i++)
        if (g_array_index(rule->decls, ns_css_decl, i).prop != NS_CSS_BACKGROUND_COLOR)
            return FALSE;
    return TRUE;
}

static void
m41_union(struct m41_rect *out, struct m41_rect box)
{
    if (box.right <= box.left || box.bottom <= box.top) return;
    if (out->right <= out->left) {
        *out = box;
        return;
    }
    out->left = MIN(out->left, box.left);
    out->top = MIN(out->top, box.top);
    out->right = MAX(out->right, box.right);
    out->bottom = MAX(out->bottom, box.bottom);
}

static gboolean
m41_block_bounds(const m13_doc *d, const ns_box *box, const ns_node *node,
                 int scroll, gboolean atomic, gboolean *found, struct m41_rect *out)
{
    if (box->dom == node) {
        /* Multiple fragments, descendants that can inherit the color and
         * independent coordinate spaces use the ordinary repaint. */
        if (*found || atomic || box->kind != NS_BOX_BLOCK || box->first_child ||
            box->inline_atomics || box->style != g_hash_table_lookup(d->styles, node) ||
            !box->parent || ns_node_is_tag(node, NS_TAG_HTML) ||
            ns_node_is_tag(node, NS_TAG_BODY) || ns_node_is_tag(node, NS_TAG_FIELDSET))
            return FALSE;
        double x = box->x + box->margin.left - d->scroll_x;
        double y = box->y + box->margin.top - scroll;
        double r = x + ns_box_border_width(box);
        double b = y + ns_box_border_height(box);
        if (!isfinite(x) || !isfinite(y) || !isfinite(r) || !isfinite(b))
            return FALSE;
        m41_union(out, (struct m41_rect){
            CLAMP(floor(x) - 1, 0, d->width), CLAMP(floor(y) - 1, 0, d->height),
            CLAMP(ceil(r) + 1, 0, d->width), CLAMP(ceil(b) + 1, 0, d->height)
        });
        *found = TRUE;
    }
    for (const ns_box *child = box->first_child; child; child = child->next_sibling)
        if (!m41_block_bounds(d, child, node, scroll, atomic, found, out))
            return FALSE;
    for (guint i = 0; box->inline_atomics && i < box->inline_atomics->len; i++) {
        const ns_box *child = g_array_index(box->inline_atomics, ns_inline_atomic, i).box;
        if (child && !m41_block_bounds(d, child, node, scroll, TRUE, found, out))
            return FALSE;
    }
    return TRUE;
}

static gboolean
m41_independent_box(const ns_style *s)
{
    if (!s) return TRUE;
    return !is_effect(ns_style_get(s, NS_CSS_BACKGROUND_IMAGE));
}

static gboolean
m41_hover_bounds(const m13_doc *d, int scroll, const ns_node *a, const ns_node *b,
                 struct m41_rect *bounds)
{
    if (!d->hover_local_background || d->nested_scroll || d->risk_count ||
        d->global_effects || d->local_effects || d->container_geometry)
        return FALSE;
    /* Avoid changing group or texture extents during a partial raster. */
    if (d->cache.count) return FALSE;
    GHashTableIter iter;
    gpointer value;
    g_hash_table_iter_init(&iter, d->styles);
    while (g_hash_table_iter_next(&iter, NULL, &value)) {
        const ns_style *s = value;
        if (!m41_independent_box(s) || !m41_independent_box(s->before) ||
            !m41_independent_box(s->after) || !m41_independent_box(s->first_line) ||
            !m41_independent_box(s->first_letter))
            return FALSE;
    }
    unsigned da = 0, db = 0;
    for (const ns_node *n = a; n; n = n->parent) da++;
    for (const ns_node *n = b; n; n = n->parent) db++;
    while (a != b) {
        const ns_node *node;
        if (da >= db && a) {
            node = a;
            a = a->parent;
            da--;
        } else {
            node = b;
            b = b->parent;
            db--;
        }
        if (!m37_hover_relevant(d, node)) continue;
        gboolean found = FALSE;
        if (!m41_block_bounds(d, d->root, node, scroll, FALSE, &found, bounds) || !found)
            return FALSE;
    }
    return TRUE;
}
