/* Keep a document position, identified by its DOM owner and inline text,
 * through a full rebuild of the box tree. Fixed and sticky chrome can
 * cover the top of the viewport without becoming the reading position. */
typedef struct {
    const ns_box *box;
    const ns_node *owner;
    double x, y, score, position, fraction;
    gsize byte;
    guint text_hash;
    gboolean text;
    gboolean ambiguous;
} reading_anchor;

typedef struct {
    double left, top, right, bottom;
    double x, y;
} reading_view;

static gboolean reading_anchor_walkable(const ns_box *box)
{
    const ns_css_value *position = box->style ?
        ns_style_get(box->style, NS_CSS_POSITION) : NULL;
    if (ns_css_keyword_is(position, "fixed") || ns_css_keyword_is(position, "sticky"))
        return FALSE;
    /* Independently scrolling subtrees have separate reading positions. */
    return !box->scrolls || (!box->scroll_max_y && !box->scroll_max_x) ||
           !box->parent || ns_node_is_tag(box->dom, NS_TAG_BODY) ||
           ns_node_is_tag(box->dom, NS_TAG_HTML);
}

static void reading_walk(const ns_box *box, const ns_node *owner, double dx, double dy,
                         const reading_view *view, reading_anchor *anchor, unsigned depth)
{
    if (!box || depth > 512 || !reading_anchor_walkable(box)) return;
    if (box->dom) owner = box->dom;
    gboolean text = box->kind == NS_BOX_INLINE && box->text && *box->text &&
                    !box->vertical_wm;
    gboolean image = box->kind == NS_BOX_IMAGE || box->kind == NS_BOX_SVG;
    if (!view || box->paint_bottom <= box->paint_top ||
        (box->paint_bottom + dy > view->top && box->paint_top + dy < view->bottom)) {
        if (owner && (text || image) && ns_paint_box_paints_itself(box)) {
            double x = box->x + dx, y = box->y + dy;
            if (image) {
                x += box->margin.left + box->border.left + box->padding.left;
                y += box->margin.top + box->border.top + box->padding.top;
            }
            if (view) {
                double right = x + box->content_width, bottom = y + box->content_height;
                if (x < right && y < bottom &&
                    x < view->right && right > view->left &&
                    y < view->bottom && bottom > view->top) {
                    double px = CLAMP(view->x, x, right);
                    double py = CLAMP(view->y, y, bottom);
                    double score = fabs(py - view->y) + fabs(px - view->x) / 4 +
                                   (text ? 0 : 24);
                    if (score < anchor->score) {
                        anchor->box = box;
                        anchor->owner = owner;
                        anchor->x = x;
                        anchor->y = y;
                        anchor->score = score;
                        anchor->text = text;
                    }
                }
            } else if (owner == anchor->owner && text == anchor->text &&
                       (!text || g_str_hash(box->text) == anchor->text_hash)) {
                if (anchor->box) anchor->ambiguous = TRUE;
                anchor->box = box;
                anchor->y = y;
            }
        }
        double cx = dx - box->scroll_x, cy = dy - box->scroll_y;
        for (const ns_box *child = box->first_child; child; child = child->next_sibling)
            reading_walk(child, owner, cx, cy, view, anchor, depth + 1);
        for (guint i = 0; box->inline_atomics && i < box->inline_atomics->len; ++i) {
            const ns_inline_atomic *a = &g_array_index(box->inline_atomics, ns_inline_atomic, i);
            if (a->box)
                reading_walk(a->box, owner, cx + box->x + a->owner_offset_x - a->box->x,
                             cy + box->y + a->owner_offset_y - a->box->y,
                             view, anchor, depth + 1);
        }
    }
}

static gboolean reading_line_y(const ns_box *box, gsize byte, double *y)
{
    if (byte >= strlen(box->text)) return FALSE;
    return ns_paint_inline_range_extents(box, byte, 1, NULL, y, NULL, NULL);
}

static reading_anchor reading_capture(const m13_doc *d, int scroll)
{
    reading_anchor anchor = {.score = INFINITY};
    if (scroll <= 0 || !d->root) return anchor;
    double top_band = MIN(96, d->height);
    reading_view view = {d->scroll_x, scroll, d->scroll_x + d->width,
                         scroll + top_band, d->scroll_x + d->width / 2.0,
                         scroll + MIN(24, top_band / 2)};
    reading_walk(d->root, NULL, 0, 0, &view, &anchor, 0);
    if (!anchor.box) return anchor;

    const ns_box *box = anchor.box;
    double py = CLAMP(view.y - anchor.y, 0, MAX(0, box->content_height - 1));
    if (anchor.text) {
        double line_y;
        double px = CLAMP(MAX(view.left, anchor.x) + 2 - anchor.x, 0, MAX(0, box->content_width - 1));
        if (!ns_paint_inline_xy_to_byte(box, px, py, &anchor.byte) ||
            !reading_line_y(box, anchor.byte, &line_y)) {
            anchor.owner = NULL;
        } else {
            anchor.text_hash = g_str_hash(box->text);
            anchor.position = anchor.y + line_y;
        }
    } else {
        anchor.position = anchor.y + py;
        anchor.fraction = py / box->content_height;
    }
    anchor.box = NULL;
    return anchor;
}

static int reading_restore(const m13_doc *d, reading_anchor anchor, int scroll)
{
    int limit = MAX(0, d->doc_height - d->height);
    if (!anchor.owner) return MIN(scroll, limit);
    reading_walk(d->root, NULL, 0, 0, NULL, &anchor, 0);
    if (!anchor.box || anchor.ambiguous) return MIN(scroll, limit);
    double offset;
    if (anchor.text) {
        if (!reading_line_y(anchor.box, anchor.byte, &offset))
            return MIN(scroll, limit);
    } else {
        offset = anchor.fraction * anchor.box->content_height;
    }
    double result = scroll + anchor.y + offset - anchor.position;
    return isfinite(result) ? (int)CLAMP(floor(result + 0.5), 0, limit) : MIN(scroll, limit);
}
