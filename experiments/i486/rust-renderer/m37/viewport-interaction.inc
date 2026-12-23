/* The html element normally supplies viewport overflow. If both axes are
 * visible, a displayed body supplies it instead. Scrollbar width belongs
 * to the viewport only when specified on the root element. */
enum {
    VIEW_SCROLL_X = 1,
    VIEW_SCROLL_Y = 2,
    VIEW_BAR_X = 4,
    VIEW_BAR_Y = 8,
    VIEW_HAS_HOVER = 16
};

static const ns_node *m37_child_tag(const ns_node *parent, ns_tag tag)
{
    for (const ns_node *n = parent ? parent->first_child : NULL; n; n = n->next_sibling)
        if (ns_node_is_tag(n, tag))
            return n;
    return NULL;
}

static const char *m37_overflow(const ns_style *style, ns_css_prop axis)
{
    const char *value = style ? ns_style_keyword(style, axis) : NULL;
    if (!value && style) value = ns_style_keyword(style, NS_CSS_OVERFLOW);
    return value ? value : "visible";
}

static gboolean m37_user_scrolls(const char *overflow)
{
    return strcmp(overflow, "hidden") != 0 && strcmp(overflow, "clip") != 0;
}

static gboolean m37_has_hover(const m13_doc *d)
{
    return d->hover_compounds && d->hover_compounds->len != 0;
}

unsigned m37_viewport_interaction(const m13_doc *d)
{
    if (!d || !d->styles) return 0;
    const ns_node *html = m37_child_tag(d->dom, NS_TAG_HTML);
    const ns_style *root = html ? g_hash_table_lookup(d->styles, html) : NULL;
    const char *x = m37_overflow(root, NS_CSS_OVERFLOW_X);
    const char *y = m37_overflow(root, NS_CSS_OVERFLOW_Y);
    if (!strcmp(x, "visible") && !strcmp(y, "visible")) {
        const ns_node *body = m37_child_tag(html, NS_TAG_BODY);
        const ns_style *style = body ? g_hash_table_lookup(d->styles, body) : NULL;
        if (style && !ns_display_is_none(ns_css_display_of(style))) {
            x = m37_overflow(style, NS_CSS_OVERFLOW_X);
            y = m37_overflow(style, NS_CSS_OVERFLOW_Y);
        }
    }
    unsigned flags = (m37_user_scrolls(x) ? VIEW_SCROLL_X : 0) |
                     (m37_user_scrolls(y) ? VIEW_SCROLL_Y : 0);
    const char *width = root ? ns_style_keyword(root, NS_CSS_SCROLLBAR_WIDTH) : NULL;
    if (!width || strcmp(width, "none")) {
        if (flags & VIEW_SCROLL_X) flags |= VIEW_BAR_X;
        if (flags & VIEW_SCROLL_Y) flags |= VIEW_BAR_Y;
    }
    if (m37_has_hover(d)) flags |= VIEW_HAS_HOVER;
    return flags;
}

/* A compound containing :hover must match its static type, id and classes
 * on some node whose hover state changes. This precheck avoids a new layout
 * when crossing ordinary text on a page whose hover rules concern links. */
static void m37_hover_selectors(GPtrArray *, const GPtrArray *);

static void m37_hover_compound(GPtrArray *out, const ns_css_simple *compound)
{
    gboolean has_hover = FALSE;
    for (guint i = 0; i < compound->pseudos->len; i++) {
        const ns_css_pseudo_pred *pseudo = &g_array_index(compound->pseudos, ns_css_pseudo_pred, i);
        has_hover |= pseudo->kind == NS_CSS_PC_HOVER;
        m37_hover_selectors(out, pseudo->of_group);
    }
    if (has_hover) g_ptr_array_add(out, (gpointer)compound);
    const GPtrArray *groups[] = {compound->matches_any, compound->matches_none,
                                compound->has_groups};
    for (unsigned i = 0; i < G_N_ELEMENTS(groups); i++)
        for (guint j = 0; groups[i] && j < groups[i]->len; j++)
            m37_hover_selectors(out, g_ptr_array_index(groups[i], j));
}

static void m37_hover_selectors(GPtrArray *out, const GPtrArray *selectors)
{
    for (guint i = 0; selectors && i < selectors->len; i++) {
        const ns_css_selector *selector = g_ptr_array_index(selectors, i);
        for (guint j = 0; j < selector->compounds->len; j++)
            m37_hover_compound(out, g_ptr_array_index(selector->compounds, j));
    }
}

static void m37_prepare_hover(m13_doc *d, const GPtrArray *sheets)
{
    if (!d->interactive) return;
    if (!d->hover_compounds) d->hover_compounds = g_ptr_array_new();
    g_ptr_array_set_size(d->hover_compounds, 0);
    for (guint i = 0; i < sheets->len; i++) {
        const ns_css_stylesheet *sheet = g_ptr_array_index(sheets, i);
        if (!ns_css_stylesheet_has_hover_rules(sheet)) continue;
        for (guint j = 0; j < sheet->rules->len; j++) {
            const ns_css_rule *rule = g_ptr_array_index(sheet->rules, j);
            m37_hover_selectors(d->hover_compounds, rule->selectors);
        }
    }
}

static gboolean m37_hover_relevant(const m13_doc *d, const ns_node *node)
{
    if (node->kind != NS_NODE_ELEMENT || !node->name) return FALSE;
    for (guint i = 0; i < d->hover_compounds->len; i++) {
        const ns_css_simple *compound = g_ptr_array_index(d->hover_compounds, i);
        if (compound->type && strcmp(compound->type, "*") &&
            !strchr(node->name, ':') && !compound->type_has_colon &&
            g_ascii_strcasecmp(compound->type, node->name))
            continue;
        const char *id = compound->id ? ns_element_get_attr(node, "id") : NULL;
        if (compound->id && (!id || strcmp(compound->id, id)))
            continue;
        guint j = 0;
        for (; j < compound->classes->len; j++) {
            const char *cls = g_ptr_array_index(compound->classes, j);
            if (!ns_node_has_class(node, cls, strlen(cls))) break;
        }
        if (j == compound->classes->len) return TRUE;
    }
    return FALSE;
}

static gboolean m37_hover_changed(const m13_doc *d, const ns_node *a, const ns_node *b)
{
    unsigned da = 0, db = 0;
    for (const ns_node *n = a; n; n = n->parent) da++;
    for (const ns_node *n = b; n; n = n->parent) db++;
    while (a != b) {
        if (da >= db && a) {
            if (m37_hover_relevant(d, a)) return TRUE;
            a = a->parent;
            da--;
        } else {
            if (m37_hover_relevant(d, b)) return TRUE;
            b = b->parent;
            db--;
        }
    }
    return FALSE;
}

/* A restyle can rebuild independently scrolling boxes. Remember offsets by
 * their principal DOM element, then clamp them to the new scroll bounds. */
typedef struct {
    double x, y;
} m37_scroll_offset;

static void m37_nested_offsets(m13_doc *d, ns_box *box, GHashTable *saved, gboolean restore)
{
    if (box->dom && box->style && box->style == g_hash_table_lookup(d->styles, box->dom)) {
        if (restore) {
            const m37_scroll_offset *offset = g_hash_table_lookup(saved, box->dom);
            if (offset) {
                box->scroll_x = CLAMP(offset->x, 0, box->scroll_max_x);
                box->scroll_y = CLAMP(offset->y, 0, box->scroll_max_y);
            }
        } else if (box->scroll_x != 0 || box->scroll_y != 0) {
            m37_scroll_offset *offset = g_new(m37_scroll_offset, 1);
            *offset = (m37_scroll_offset){box->scroll_x, box->scroll_y};
            g_hash_table_replace(saved, (gpointer)box->dom, offset);
        }
    }
    for (ns_box *child = box->first_child; child; child = child->next_sibling)
        m37_nested_offsets(d, child, saved, restore);
    for (guint i = 0; box->inline_atomics && i < box->inline_atomics->len; i++) {
        ns_box *child = g_array_index(box->inline_atomics, ns_inline_atomic, i).box;
        if (child) m37_nested_offsets(d, child, saved, restore);
    }
}
