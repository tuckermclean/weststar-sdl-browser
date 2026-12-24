#define M42_MAX_TARGETS 24

struct m42_targets {
    const ns_node *nodes[M42_MAX_TARGETS];
    unsigned count;
};

static const ns_node *m32_next_node(const m13_doc *, const ns_node *);

static gboolean
m42_collect_color_selectors(const ns_css_stylesheet *sheet, ns_css_rule *rule, GPtrArray *out)
{
    if (sheet->host_scope || (rule->scopes && rule->scopes->len)) return FALSE;
    m41_materialize_rule(sheet, rule);
    if ((rule->vars && g_hash_table_size(rule->vars)) ||
        (rule->pending && rule->pending->len))
        return FALSE;
    for (guint i = 0; rule->decls && i < rule->decls->len; i++) {
        switch (g_array_index(rule->decls, ns_css_decl, i).prop) {
        case NS_CSS_BACKGROUND_COLOR:
        case NS_CSS_BORDER_TOP_COLOR:
        case NS_CSS_BORDER_RIGHT_COLOR:
        case NS_CSS_BORDER_BOTTOM_COLOR:
        case NS_CSS_BORDER_LEFT_COLOR:
        case NS_CSS_OUTLINE_COLOR:
        case NS_CSS_COLOR:
        case NS_CSS_TEXT_DECORATION_COLOR:
            break;
        default:
            return FALSE;
        }
    }
    for (guint i = 0; i < rule->selectors->len; i++) {
        const ns_css_selector *sel = g_ptr_array_index(rule->selectors, i);
        if (sel->pseudo_element != NS_CSS_PE_NONE &&
            sel->pseudo_element != NS_CSS_PE_BEFORE && sel->pseudo_element != NS_CSS_PE_AFTER)
            return FALSE;
        gboolean hover = FALSE;
        for (guint j = 0; j < sel->compounds->len; j++) {
            const ns_css_simple *simple = g_ptr_array_index(sel->compounds, j);
            if (simple->matches_any || simple->matches_none || simple->has_groups) return FALSE;
            for (guint k = 0; k < simple->pseudos->len; k++) {
                const ns_css_pseudo_pred *p = &g_array_index(simple->pseudos, ns_css_pseudo_pred, k);
                if (p->of_group || p->kind == NS_CSS_PC_SCOPE) return FALSE;
                hover |= p->kind == NS_CSS_PC_HOVER;
            }
        }
        if (hover) {
            if (out->len == 32) return FALSE;
            g_ptr_array_add(out, (gpointer)sel);
        }
    }
    return TRUE;
}

/* Consider both states, including selectors whose subject is a sibling
 * or descendant of the box under the pointer. For generated content the
 * subject's subtree includes its ::before and ::after boxes. */
static gboolean
m42_hover_targets(const m13_doc *d, const ns_node *old, const ns_node *target,
                  struct m42_targets *out)
{
    if (!d->hover_color_safe || !d->hover_color_selectors->len) return FALSE;
    for (const ns_node *node = d->dom; node; node = m32_next_node(d, node)) {
        if (node->kind != NS_NODE_ELEMENT) continue;
        for (guint i = 0; i < d->hover_color_selectors->len; i++) {
            ns_css_selector sel = *(const ns_css_selector *)g_ptr_array_index(d->hover_color_selectors, i);
            sel.pseudo_element = NS_CSS_PE_NONE;
            ns_css_set_hover_node(old);
            gboolean before = ns_css_selector_matches(&sel, node);
            ns_css_set_hover_node(target);
            if (before == ns_css_selector_matches(&sel, node)) continue;
            if (out->count == M42_MAX_TARGETS || ns_node_is_tag(node, NS_TAG_HTML) ||
                ns_node_is_tag(node, NS_TAG_BODY))
                return FALSE;
            out->nodes[out->count++] = node;
            break;
        }
    }
    return out->count != 0;
}

static gboolean
m42_settled_bounds(const m13_doc *d)
{
    if (d->nested_scroll || d->container_geometry) return FALSE;
    for (unsigned i = 0; i < d->cache.count; i++)
        if (!d->cache.entries[i].attempted) return FALSE;
    return TRUE;
}

static gboolean
m42_in_targets(const struct m42_targets *targets, const ns_node *node)
{
    for (const ns_node *n = node; n; n = n->parent)
        for (unsigned i = 0; i < targets->count; i++)
            if (targets->nodes[i] == n) return TRUE;
    return FALSE;
}

struct m42_extent {
    double top, bottom;
};

/* A native field is painted by its owning inline run. Include the
 * entire run, including glyph overhang, rise and control chrome. */
static double
m42_inline_pad(const ns_box *b)
{
    double em = ns_css_length_or(b->style ? ns_style_get(b->style, NS_CSS_FONT_SIZE) : NULL, 16);
    double rise = 0, control = 0;
    for (guint i = 0; b->attrs && i < b->attrs->len; i++) {
        const ns_inline_attr *attr = &g_array_index(b->attrs, ns_inline_attr, i);
        if (attr->kind == NS_INLINE_FONT_SIZE)
            em = MAX(em, attr->font_size_px);
        if (attr->kind == NS_INLINE_RISE)
            rise = MAX(rise, fabs(attr->rise_px));
        if (ns_inline_attr_has_control(attr->kind) && attr->control)
            control = MAX(control, attr->control->box_h);
    }
    return 2 * em + rise + control;
}

static gboolean
m42_paint_extent(const ns_box *b, const struct m42_targets *targets, double dy,
                 gboolean enclosed, gboolean unsupported, unsigned depth, struct m42_extent *out)
{
    if (depth > 512) return FALSE;
    double pad = 1;
    unsigned risk = style_risk(b->style, &pad, 0);
    unsupported |= (risk & RISK_GLOBAL) != 0;
    gboolean affected = enclosed || m42_in_targets(targets, b->dom);
    gboolean inline_affected = FALSE;
    for (guint i = 0; b->attrs && i < b->attrs->len; i++) {
        const ns_inline_attr *a = &g_array_index(b->attrs, ns_inline_attr, i);
        if (affected || m42_in_targets(targets, a->dom)) {
            inline_affected = TRUE;
            if (style_risk(a->style, &pad, 0) & RISK_GLOBAL)
                unsupported = TRUE;
        }
    }
    if (affected || inline_affected) {
        if (unsupported) return FALSE;
        if (b->style) {
            double outline = ns_css_length_or(ns_style_get(b->style, NS_CSS_OUTLINE_WIDTH), 0);
            double offset = ns_css_length_or(ns_style_get(b->style, NS_CSS_OUTLINE_OFFSET), 0);
            pad = MAX(pad, 1 + outline + fabs(offset));
        }
        if (b->kind == NS_BOX_INLINE) pad += m42_inline_pad(b);
        double y = b->y + dy + b->margin.top;
        double bottom = y + ns_box_border_height(b);
        if (!isfinite(y - pad) || !isfinite(bottom + pad) || y > bottom)
            return FALSE;
        out->top = MIN(out->top, y - pad);
        out->bottom = MAX(out->bottom, bottom + pad);
    }
    dy -= b->scroll_y;
    for (const ns_box *child = b->first_child; child; child = child->next_sibling)
        if (!m42_paint_extent(child, targets, dy, affected, unsupported, depth + 1, out))
            return FALSE;
    for (guint i = 0; b->inline_atomics && i < b->inline_atomics->len; i++) {
        const ns_inline_atomic *a = &g_array_index(b->inline_atomics, ns_inline_atomic, i);
        if (a->box && !m42_paint_extent(a->box, targets, dy + b->y + a->owner_offset_y - a->box->y,
                                       affected, unsupported, depth + 1, out))
            return FALSE;
    }
    return TRUE;
}

static gboolean
m42_reference_bounds(const m13_doc *d, const struct m42_targets *targets,
                     int scroll, struct m41_rect *bounds)
{
    if (!m42_settled_bounds(d)) return FALSE;
    struct m42_extent ext = {INFINITY, -INFINITY};
    if (!m42_paint_extent(d->root, targets, 0, FALSE, FALSE, 0, &ext) || ext.top > ext.bottom)
        return FALSE;
    /* Filter groups, gradients and fixed backgrounds elsewhere on the
     * page keep the full painter's original width and band boundaries. */
    int top = (int)CLAMP(floor(ext.top - scroll), 0, d->height);
    int bottom = (int)CLAMP(ceil(ext.bottom - scroll), 0, d->height);
    if (top < bottom)
        m41_union(bounds, (struct m41_rect){0, top / BAND_H * BAND_H, d->width,
                  MIN(d->height, ((bottom + BAND_H - 1) / BAND_H) * BAND_H)});
    return TRUE;
}

static const char *
m42_native_field_run(const ns_box *b, const ns_node *node, unsigned depth)
{
    if (depth > 512) return NULL;
    for (guint i = 0; b->attrs && i < b->attrs->len; i++) {
        const ns_inline_attr *a = &g_array_index(b->attrs, ns_inline_attr, i);
        if (a->dom == node && (a->kind == NS_INLINE_INPUT_FIELD ||
                               a->kind == NS_INLINE_INPUT_FIELD_FOCUSED))
            return b->text;
    }
    for (const ns_box *child = b->first_child; child; child = child->next_sibling) {
        const char *text = m42_native_field_run(child, node, depth + 1);
        if (text) return text;
    }
    for (guint i = 0; b->inline_atomics && i < b->inline_atomics->len; i++) {
        const ns_inline_atomic *a = &g_array_index(b->inline_atomics, ns_inline_atomic, i);
        const char *text = a->box ? m42_native_field_run(a->box, node, depth + 1) : NULL;
        if (text) return text;
    }
    return NULL;
}

void m32_edit(m13_doc *, ns_node *, const char *, size_t);

void
m42_focus(m13_doc *d, int scroll, ns_node *node, size_t caret)
{
    if (!d || !d->root) return;
    struct m42_targets targets = {0};
    if (d->focused) targets.nodes[targets.count++] = d->focused;
    if (node && node != d->focused) targets.nodes[targets.count++] = node;
    struct m41_rect bounds = {0};
    char *before[2] = {0};
    gboolean local = targets.count && m42_reference_bounds(d, &targets, scroll, &bounds);
    for (unsigned i = 0; local && i < targets.count; i++) {
        const ns_node *field = targets.nodes[i];
        const char *text = ns_node_is_tag(field, NS_TAG_INPUT)
            ? m42_native_field_run(d->root, field, 0) : NULL;
        if (!text) local = FALSE;
        else before[i] = g_strdup(text);
    }

    d->hover_damage = (struct m41_rect){0};
    m32_edit(d, node, NULL, caret);
    /* Focusing can scroll a long value within the input. Require the
     * painted run's text to stay stable before reusing other bands. */
    for (unsigned i = 0; local && d->root && i < targets.count; i++)
        local = g_strcmp0(before[i], m42_native_field_run(d->root, targets.nodes[i], 0)) == 0;
    if (local && d->root && m42_reference_bounds(d, &targets, scroll, &bounds))
        d->hover_damage = bounds;
    for (unsigned i = 0; i < targets.count; i++) g_free(before[i]);
}
