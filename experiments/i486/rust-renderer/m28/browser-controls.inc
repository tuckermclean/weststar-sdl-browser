/* Browser-only input over the existing DOM, layout hit tests and form collector. */

static void m32_hit_point(m13_doc *d, int scroll, int x, int y, double *px, double *py)
{
    scroll = clamp_scroll(d, scroll);
    ns_box_set_hit_viewport(d->scroll_x / d->zoom, scroll / d->zoom);
    *px = (x + d->scroll_x) / d->zoom;
    *py = (y + scroll) / d->zoom;
}

static gboolean m32_nested_box(const ns_box *box)
{
    return box && box->parent && !ns_node_is_tag(box->dom, NS_TAG_HTML) &&
           !ns_node_is_tag(box->dom, NS_TAG_BODY);
}

static gboolean m32_set_block_scroll(m13_doc *d, ns_box *box, double x, double y)
{
    double old_x = box->scroll_x, old_y = box->scroll_y;
    box->scroll_x = CLAMP(x, 0, box->scroll_max_x);
    box->scroll_y = CLAMP(y, 0, box->scroll_max_y);
    if (old_x == box->scroll_x && old_y == box->scroll_y) return FALSE;
    ns_box_scroll_snap_from(box, old_x, old_y);
    clear_scroll_cache(d);
    d->reset_view = TRUE;
    return TRUE;
}

int m32_scroll_block(m13_doc *d, int scroll, int x, int y, int dx, int dy)
{
    if (!d || !d->nested_scroll || x < 0 || y < 0) return 0;
    double px, py;
    m32_hit_point(d, scroll, x, y, &px, &py);
    ns_box *box = ns_box_hit_scrollable(d->root, px, py);
    if (!m32_nested_box(box)) return 0;
    return m32_set_block_scroll(d, box, box->scroll_x + dx / d->zoom,
                               box->scroll_y + dy / d->zoom);
}

/* Match the nested scrollbar geometry in paint_tree. */
static double m32_track_click(double point, double track, double port,
                               double max, double current)
{
    double thumb = CLAMP(track * port / (port + max), MIN(16.0, track), track);
    double travel = track - thumb;
    if (travel <= 0.0) return current;
    double start = travel * current / max;
    if (point >= start && point <= start + thumb) return current;
    return (point - thumb / 2.0) * max / travel;
}

int m32_block_bar(m13_doc *d, int scroll, int x, int y)
{
    if (!d || !d->nested_scroll) return 0;
    double px, py, lx, ly;
    m32_hit_point(d, scroll, x, y, &px, &py);
    ns_box *box = ns_box_hit_scrollbar(d->root, px, py, &lx, &ly);
    if (!m32_nested_box(box)) return 0;
    const char *width = box->style ? ns_style_keyword(box->style, NS_CSS_SCROLLBAR_WIDTH) : NULL;
    if (width && !strcmp(width, "none")) return 0;
    double size = width && !strcmp(width, "thin") ? 5.0 : 8.0;
    double w = box->content_width + box->padding.left + box->padding.right;
    double h = box->content_height + box->padding.top + box->padding.bottom;
    lx -= box->x + box->margin.left + box->border.left + 1.0;
    ly -= box->y + box->margin.top + box->border.top + 1.0;
    if (box->scroll_max_y > 0 && h > 16 && ly >= 0 && ly < h - 2 &&
        lx >= w - size - 2 && lx < w - 2) {
        double target = m32_track_click(ly, h - 2, h, box->scroll_max_y, box->scroll_y);
        return 1 + m32_set_block_scroll(d, box, box->scroll_x, target);
    }
    double track = w - 2 - (box->scroll_max_y > 0 ? size : 0);
    if (box->scroll_max_x > 0 && w > 16 && lx >= 0 && lx < track &&
        ly >= h - size - 2 && ly < h - 2) {
        double target = m32_track_click(lx, track, w, box->scroll_max_x, box->scroll_x);
        return 1 + m32_set_block_scroll(d, box, target, box->scroll_y);
    }
    return 0;
}

static gboolean m32_editable(const ns_node *node)
{
    return ns_node_is_text_input(node) && !ns_element_effectively_disabled(node) &&
           !ns_element_get_attr(node, "readonly");
}

static const ns_node *m32_next_node(const m13_doc *d, const ns_node *node)
{
    if (node->first_child) return node->first_child;
    while (node != d->dom && !node->next_sibling) node = node->parent;
    return node == d->dom ? NULL : node->next_sibling;
}

static const ns_node *m32_hit_control(m13_doc *d, int scroll, int x, int y)
{
    double px, py;
    m32_hit_point(d, scroll, x, y, &px, &py);
    for (const ns_node *n = ns_box_hit_dom(d->root, px, py); n; n = n->parent)
        if (ns_node_is_tag(n, NS_TAG_INPUT) || ns_node_is_tag(n, NS_TAG_TEXTAREA) ||
            ns_node_is_tag(n, NS_TAG_BUTTON) || ns_node_is_tag(n, NS_TAG_LABEL)) {
            if (!ns_node_is_tag(n, NS_TAG_LABEL)) return n;
            const char *id = ns_element_get_attr(n, "for");
            if (id && *id) return ns_node_find_by_id(d->dom, id);
            for (const ns_node *c = n->first_child; c; c = c->next_sibling)
                if (m32_editable(c)) return c;
        }
    return NULL;
}

const ns_node *m32_control(m13_doc *d, int scroll, int x, int y)
{
    return d ? m32_hit_control(d, scroll, x, y) : NULL;
}

int m32_control_kind(const ns_node *node)
{
    if (!node || ns_element_effectively_disabled(node)) return 0;
    if (m32_editable(node)) return 1;
    if (ns_form_is_submit_trigger(node)) return 2;
    const char *type = ns_element_get_attr(node, "type");
    if (type && !g_ascii_strcasecmp(type, "checkbox")) return 3;
    return 0;
}

const char *m32_value(const ns_node *node)
{
    return node ? ns_node_editable_value(node) : NULL;
}

void m32_edit(m13_doc *d, ns_node *node, const char *value, size_t caret)
{
    if (!d || !d->root) return;
    d->focused = node;
    d->caret = caret;
    if (node && value) ns_node_set_editable_value(node, value);
    m30_relayout_images(d);
    d->reset_view = TRUE;
}

const ns_node *m32_tab(m13_doc *d, const ns_node *node, int reverse)
{
    if (!d) return NULL;
    const ns_node *prior = NULL, *first = NULL;
    gboolean after = !node;
    for (const ns_node *n = d->dom; n; n = m32_next_node(d, n)) {
        if (n == node) {
            if (reverse && prior) return prior;
            after = TRUE;
            continue;
        }
        if (!m32_editable(n) || (!ns_box_find(d->root,n) &&
            !ns_box_inline_rect_for_dom(d->root,n,NULL,NULL,NULL,NULL)))
            continue;
        if (!first) first = n;
        if (!reverse && after) return n;
        prior = n;
    }
    return reverse ? prior : first;
}

void m32_check(m13_doc *d, ns_node *node)
{
    if (!d || m32_control_kind(node) != 3) return;
    ns_element_set_attr(node, "data-nd-checked", ns_input_is_checked(node) ? "0" : "1");
    m32_edit(d, NULL, NULL, 0);
}

/* The offline form collector uses UTF-8 in the already UTF-8 document. */
static void m32_encode_field(GString *out, const char *text)
{
    for (const unsigned char *p = (const unsigned char *)text; p && *p; ++p) {
        unsigned char c = *p;
        if (g_ascii_isalnum(c) || c == '*' || c == '-' || c == '.' || c == '_')
            g_string_append_c(out, c);
        else if (c == ' ')
            g_string_append_c(out, '+');
        else {
            static const char hex[] = "0123456789ABCDEF";
            char escaped[] = { '%', hex[c >> 4], hex[c & 15] };
            g_string_append_len(out, escaped, sizeof escaped);
        }
    }
}

void ns_form_urlencoded_append_pair(GString *out, gboolean *first,
                                    const char *name, const char *value)
{
    if (!*first) g_string_append_c(out, '&');
    *first = FALSE;
    m32_encode_field(out, name);
    g_string_append_c(out, '=');
    m32_encode_field(out, value);
}

typedef void (*m32_form_callback)(void *, int, const char *, const char *, size_t);

int m32_submit(m13_doc *d, const ns_node *node, m32_form_callback save, void *ctx)
{
    if (!d || !node || !save) return 0;
    const ns_node *form = ns_form_owner(node, d->dom);
    if (!form) return 0;
    const ns_node *submitter = ns_form_is_submit_trigger(node) ? node : NULL;
    if (!submitter) {
        for (const ns_node *n = d->dom; n; n = m32_next_node(d,n)) {
            if (ns_form_is_submit_trigger(n) && ns_form_owner(n,d->dom) == form) {
                if (ns_element_effectively_disabled(n)) return 0;
                submitter = n;
                break;
            }
        }
    }
    if (!ns_element_get_attr(form, "novalidate") &&
        !(submitter && ns_element_get_attr(submitter, "formnovalidate")) &&
        ns_form_first_invalid(form, d->dom, d->dom))
        return -1;

    const char *method = submitter ? ns_element_get_attr(submitter, "formmethod") : NULL;
    if (!method) method = ns_element_get_attr(form, "method");
    gboolean post = method && !g_ascii_strcasecmp(method, "post");
    const char *enctype = submitter ? ns_element_get_attr(submitter, "formenctype") : NULL;
    if (!enctype) enctype = ns_element_get_attr(form, "enctype");
    if (post && enctype && g_ascii_strcasecmp(enctype, "application/x-www-form-urlencoded"))
        return -2;
    const char *action = submitter ? ns_element_get_attr(submitter, "formaction") : NULL;
    if (!action) action = ns_element_get_attr(form, "action");
    GString *query = g_string_new(NULL);
    gboolean first = TRUE;
    ns_form_collect_inputs(form, d->dom, d->dom, query, &first, submitter);
    gboolean fits = query->len <= 65536;
    if (fits) save(ctx, post, action ? action : "", query->str, query->len);
    g_string_free(query, TRUE);
    return fits ? 1 : -2;
}
