"""Apply the CSS layout corrections to the generated reading build."""
from pathlib import Path
import sys


def edit(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Expected one occurrence of {old!r}, found {text.count(old)}")
    return text.replace(old, new)


engine_path, layout_path, css_path, paint_path, images_path = map(Path, sys.argv[1:])
engine = engine_path.read_text()
layout = layout_path.read_text()
css = css_path.read_text()
paint = paint_path.read_text()
images = images_path.read_text()

# Block origins in the box tree are margin edges. Inline fragment rects
# already include their offsets and are handled by the existing fallback.
engine = edit(engine, 'if(b->dom==n){*out=b->y+dy;return 1;}',
              'if(b->dom==n){*out=b->y+b->margin.top+dy;return 1;}')

# An object whose data is a supported inline image is replaced. Unsupported
# data, failed decodes, plugins and embedded documents use their DOM fallback.
# The image fetcher checks dimensions, encoding and the shared cache budget.
engine = edit(engine, 'ns_image *ns_image_cache_insert_encoded(',
              '''ns_image *m36_object_image(ns_image_cache *cache, const char *url)
{
    return image_cache_fetch_now(cache, url);
}

ns_image *ns_image_cache_insert_encoded(''')
layout = edit(layout, 'static gboolean\nis_inline_level_replaced(',
              '''static ns_image *object_inline_image(const ns_node *);

static gboolean
is_inline_level_replaced(''')
layout = edit(layout, '          ns_node_is_tag(n, NS_TAG_CANVAS)))\n        return FALSE;',
              '''          ns_node_is_tag(n, NS_TAG_CANVAS) ||
          (ns_node_is_tag(n, NS_TAG_OBJECT) && object_inline_image(n))))
        return FALSE;''')
layout = edit(layout, '    const char *nm = n->name;\n    if (strcmp(nm, "button") == 0) {',
              '''    const char *nm = n->name;
    if (ns_node_is_tag(n, NS_TAG_OBJECT) && object_inline_image(n))
        return is_inline_level_replaced(n, styles);
    if (strcmp(nm, "button") == 0) {''')
layout = edit(layout, 'static const char    *g_base_url_for_layout;',
              '''static const char    *g_base_url_for_layout;
extern ns_image *m36_object_image(ns_image_cache *, const char *);

static ns_image *
object_inline_image(const ns_node *n)
{
    if (!g_image_cache_for_layout) return NULL;
    const char *url = ns_element_get_attr(n, "data");
    const char *type = ns_element_get_attr(n, "type");
    if (!url || !g_str_has_prefix(url, "data:image/") ||
        (type && *type && g_ascii_strncasecmp(type, "image/", 6) != 0))
        return NULL;
    return m36_object_image(g_image_cache_for_layout, url);
}''')
layout = edit(layout, '''    if (n->name && (ns_node_is_tag(n, NS_TAG_IMG) ||
                    ns_node_is_tag(n, NS_TAG_PICTURE))) {''',
              '''    if (ns_node_is_tag(n, NS_TAG_OBJECT)) {
        ns_image *image = object_inline_image(n);
        if (image) {
            ns_box *box = box_new(NS_BOX_IMAGE);
            box->dom = n;
            box->style = s;
            ns_box_media *media = ns_box_media_ensure(box);
            media->image = image;
            media->image_src = g_strdup(ns_element_get_attr(n, "data"));
            media->image_density = 1.0;
            collect_box_bg_image(box, s);
            return box;
        }
    }

    if (n->name && (ns_node_is_tag(n, NS_TAG_IMG) ||
                    ns_node_is_tag(n, NS_TAG_PICTURE))) {''')
layout = edit(layout, 'if (box->dom && ns_node_is_tag(box->dom, NS_TAG_IMG) &&\n        w < 0',
              'if (box->kind == NS_BOX_IMAGE &&\n        w < 0')

# CSS tables with direct cells generate an anonymous row, including anonymous
# cells around consecutive siblings whose display is not table-cell.
layout = edit(layout, '''        if (cs && style_is_none(cs)) continue;
        if (is_cell_element(c, styles)) {''',
              '''        if ((cs && style_is_none(cs)) || is_table_caption(c, styles) ||
            ns_node_is_tag(c, NS_TAG_COL) || ns_node_is_tag(c, NS_TAG_COLGROUP))
            continue;
        if (is_cell_element(c, styles)) {''')
layout = edit(layout, '''        ns_box *row = build_row_from_cell_run(n->first_child, NULL, n, styles);
        if (row) box_append_child(table, row);''',
              '''        ns_box *row = build_table_row(n, styles);
        row->dom = NULL;
        row->style = NULL;
        box_append_child(table, row);''')
layout = edit(layout, '''        box->content_height = cursor_y - inner_y;
        return;
    }

    double hsp''',
              '''        double measured = cursor_y - inner_y;
        const ns_css_value *height = box->style
            ? ns_style_get(box->style, NS_CSS_HEIGHT) : NULL;
        box->content_height = MAX(measured,
            resolve_used_height(box, height, parent_content_width, -1));
        if (!explicit_width && measured == 0)
            box->content_width = 0;
        return;
    }

    double hsp''')
layout = edit(layout, '        } else if (natural_sum == 0) {',
              '        } else if (natural_sum == 0 && explicit_width) {')

# Keep both extrema through adjoining empty blocks. A collapsed sum is
# insufficient to combine a later margin of either sign.
layout = edit(layout, '''/* True for an empty uncleared block without height, vertical padding or border. */
static gboolean
empty_block_collapses_through(const ns_box *box, int clear)
{
    return box && box->kind == NS_BOX_BLOCK && clear == 0 &&
           box->content_height <= 0 &&
           box->padding.top <= 0 && box->padding.bottom <= 0 &&
           box->border.top <= 0 && box->border.bottom <= 0;
}''', '''typedef struct {
    double positive;
    double negative;
} adjoining_margins;

static adjoining_margins
adjoin_margin(adjoining_margins margins, double margin)
{
    margins.positive = MAX(margins.positive, margin);
    margins.negative = MIN(margins.negative, margin);
    return margins;
}

static double
adjoined_margin(adjoining_margins margins)
{
    return margins.positive + margins.negative;
}

/* An empty block can collapse its own margins and those of empty children. */
static gboolean
empty_block_margins(const ns_box *box, int clear, adjoining_margins *margins)
{
    if (box->kind != NS_BOX_BLOCK || clear || box->content_height > 0 ||
        box->padding.top || box->padding.bottom || box->border.top ||
        box->border.bottom || box_establishes_bfc(box))
        return FALSE;
    adjoining_margins pending = *margins;
    for (const ns_box *child = box->first_child; child; child = child->next_sibling) {
        if (style_is_absolute_or_fixed(child->style) || float_side_of(child->style) >= 0)
            continue;
        if (!empty_block_margins(child, clear_kind_of(child->style), &pending))
            return FALSE;
    }
    double width = box->parent ? box->parent->content_width : 0;
    ns_edges margin, padding, border;
    edges_from_style(box->style, width, &margin, &padding, &border);
    *margins = adjoin_margin(adjoin_margin(pending, margin.top), margin.bottom);
    return TRUE;
}''')
layout = edit(layout, '''                gboolean at_top, double child_top, double prev_bottom)
{
    double gap = collapsed_margin(child_top, prev_bottom);''',
              '''                gboolean at_top, double child_top, adjoining_margins prev_bottom)
{
    double gap = adjoined_margin(adjoin_margin(prev_bottom, child_top));''')
layout = edit(layout, '    double prev_margin_bottom = 0;',
              '    adjoining_margins prev_margin_bottom = {0};')
layout = edit(layout, '            double float_y = cursor_y;',
              '            double float_y = cursor_y + adjoined_margin(prev_margin_bottom);')
layout = edit(layout, '''            if (clr) {
                double y_after_clear = floats_clear_y(floats, cursor_y, clr);
                if (y_after_clear > cursor_y) cursor_y = y_after_clear;
            }
            double left_off''',
              '''            if (clr) {
                double y_after_clear = floats_clear_y(floats, cursor_y, clr);
                if (y_after_clear > cursor_y) {
                    at_top = FALSE;
                    cursor_y = y_after_clear;
                }
            }
            double left_off''')
layout = edit(layout, '''            if (empty_block_collapses_through(c, clr)) {
                cursor_y -= gap;
                prev_margin_bottom = collapsed_margin(
                    collapsed_margin(prev_margin_bottom, mt),
                    c->margin.bottom);
            } else {
                cursor_y += ns_box_border_height(c);
                prev_margin_bottom = c->margin.bottom;
            }''',
              '''            if (empty_block_margins(c, clr, &prev_margin_bottom)) {
                cursor_y -= gap;
            } else {
                cursor_y += ns_box_border_height(c);
                prev_margin_bottom = adjoin_margin((adjoining_margins){0},
                                                   c->margin.bottom);
            }''')
layout = edit(layout, '''                                        prev_margin_bottom, 0);
            prev_margin_bottom = 0;''',
              '''                                        0, prev_margin_bottom);
            prev_margin_bottom = (adjoining_margins){0};''')
layout = edit(layout, '''        box->margin.bottom = collapsed_margin(box->margin.bottom,
                                              prev_margin_bottom);
    } else {
        cursor_y += prev_margin_bottom;''',
              '''        box->margin.bottom =
            adjoined_margin(adjoin_margin(prev_margin_bottom, box->margin.bottom));
    } else {
        cursor_y += adjoined_margin(prev_margin_bottom);''')

# Permit larger inline image URLs while keeping the original network key cap
# and total retained key budget. The resource decoder has a separate byte cap.
engine = edit(engine, '#define KEY_CAP 2048',
              '#define KEY_CAP 2048\n#define DATA_IMAGE_KEY_CAP (16u * 1024u)')
engine = edit(engine, 'struct ns_image_cache {\n    unsigned count;',
              'struct ns_image_cache {\n    unsigned count;\n    size_t key_bytes;')
images = edit(images, '''    if (!cache || !url || !*url || strlen(url) > KEY_CAP)
        return NULL;''',
              '''    if (!cache || !url || !*url) return NULL;
    size_t length = strlen(url);
    size_t limit = g_str_has_prefix(url, "data:image/") ? DATA_IMAGE_KEY_CAP : KEY_CAP;
    if (length > limit) return NULL;''')
images = edit(images, '''    if (cache->count == ENTRIES)
        return NULL;
    struct image_entry *entry = &cache->entries[cache->count++];
    entry->key = g_strdup(url);''',
              '''    if (cache->count == ENTRIES ||
        length + 1 > ENTRIES * (KEY_CAP + 1u) - cache->key_bytes)
        return NULL;
    struct image_entry *entry = &cache->entries[cache->count++];
    entry->key = g_strdup(url);
    cache->key_bytes += length + 1;''')

# A negative final child margin can move flow upward, but the parent still
# has a nonnegative used content height.
layout = edit(layout, '    double measured = cursor_y - inner_y + legend_extra;',
              '    double measured = MAX(cursor_y - inner_y + legend_extra, 0);')

# Shorthand tokenizers should see comments as separators, including comments
# between a background image and its repeat or attachment keywords.
css = edit(css, '        char *raw_vtext = g_strndup(vstart, (gsize)(vend - vstart));\n',
           '''        char *raw_vtext = g_strndup(vstart, (gsize)(vend - vstart));
        if (strstr(raw_vtext, "/*")) {
            char *plain = ns_css_strip_comments(raw_vtext);
            g_free(raw_vtext);
            raw_vtext = plain;
        }
''')

# Squared solid borders with different colors meet at the corresponding inner
# corner. Preserve the existing inexpensive strokes for straight, single-color
# sides and reuse the hard-edge rasterizer for the degenerate CSS triangles.
paint = edit(paint, '''        for (int i = 0; !drew_uniform && i < 4; i++) {''',
             '''        gboolean joined_solid = FALSE;
        if (!drew_uniform) {
            int solid_sides = 0;
            const ns_css_value *first_color = NULL;
            gboolean differing_color = FALSE;
            for (int i = 0; i < 4; i++) {
                if (sides[i].w <= 0) continue;
                if (!keyword_is(sides[i].style, "solid")) {
                    solid_sides = 0;
                    break;
                }
                const ns_css_value *color = sides[i].col;
                if (solid_sides && color != first_color &&
                    (!color || !first_color || color->kind != NS_CSS_V_COLOR ||
                     first_color->kind != NS_CSS_V_COLOR ||
                     memcmp(&color->u.color, &first_color->u.color,
                            sizeof color->u.color) != 0))
                    differing_color = TRUE;
                if (!solid_sides) first_color = color;
                solid_sides++;
            }
            joined_solid = solid_sides > 1 && differing_color;
        }
        if (joined_solid) {
            double x1 = border_x + border_w, y1 = border_y + border_h;
            const double outer_x[] = {border_x, x1, x1, border_x};
            const double outer_y[] = {border_y, border_y, y1, y1};
            const double inner_x[] = {border_x + b->border.left, x1 - b->border.right,
                                      x1 - b->border.right, border_x + b->border.left};
            const double inner_y[] = {border_y + b->border.top, border_y + b->border.top,
                                      y1 - b->border.bottom, y1 - b->border.bottom};
            gfx_save(cr);
            gfx_set_antialias(cr, GFX_ANTIALIAS_NONE);
            for (int i = 0; i < 4; i++) {
                if (sides[i].w <= 0) continue;
                int next = (i + 1) % 4;
                rgba color = rgba_of(sides[i].col ? sides[i].col
                                                  : ns_style_get(s, NS_CSS_COLOR),
                                     0, 0, 0, 1);
                if (color.a <= 0) continue;
                set_source_rgba(cr, color);
                gfx_move_to(cr, outer_x[i], outer_y[i]);
                gfx_line_to(cr, outer_x[next], outer_y[next]);
                gfx_line_to(cr, inner_x[next], inner_y[next]);
                gfx_line_to(cr, inner_x[i], inner_y[i]);
                gfx_close_path(cr);
                gfx_fill(cr);
            }
            gfx_restore(cr);
        }
        for (int i = 0; !drew_uniform && !joined_solid && i < 4; i++) {''')

# Keep block decorations below neighboring floats while painting ordinary
# inline content after the floats. Carry the pending inline list only through
# flow boxes that share the same paint coordinates and clip.
paint = edit(paint, 'static GPtrArray     *g_paint_deferred_list;',
             '''static GPtrArray     *g_paint_deferred_list;
static GPtrArray     *g_flow_inlines;''')
paint = edit(paint, '    double dbg_e0 = 0, dbg_e1 = 0, dbg_e2 = 0, dbg_e3 = 0;',
             '''    if (g_flow_inlines && b->kind == NS_BOX_INLINE) {
        g_ptr_array_add(g_flow_inlines, (gpointer)b);
        return;
    }
    double dbg_e0 = 0, dbg_e1 = 0, dbg_e2 = 0, dbg_e3 = 0;''')
paint = edit(paint, '''    gboolean any_z = FALSE;
    for (const ns_box *c = b->first_child; c; c = c->next_sibling) {''',
             '''    gboolean any_z = FALSE;
    gboolean has_flow_float = FALSE;
    for (const ns_box *c = b->first_child; c; c = c->next_sibling) {''')
paint = edit(paint, '''        e.key = box_paint_key(c);
        if (e.key != 0) any_z = TRUE;''',
             '''        e.key = box_paint_key(c);
        if (e.key != 0) any_z = TRUE;
        if (e.key == 1) has_flow_float = TRUE;''')
paint = edit(paint, '''    for (guint i = 0; i < n_children; i++)
        paint_walk(cr, entries[i].box, highlight);''',
             '''    GPtrArray *outer_inlines = g_flow_inlines;
    if (own_layer_scope || has_sticky || b == g_paint_flush_box)
        g_flow_inlines = NULL;
    if (has_flow_float && n_children > 1) {
        GPtrArray *inlines = g_ptr_array_new();
        for (guint i = 0; i < n_children; i++) {
            const ns_box *child = entries[i].box;
            g_flow_inlines = entries[i].key == 0 &&
                !box_defers_to_positioned_layer(child) ? inlines : NULL;
            paint_walk(cr, child, highlight);
        }
        g_flow_inlines = NULL;
        for (guint i = 0; i < inlines->len; i++)
            paint_walk(cr, inlines->pdata[i], highlight);
        g_ptr_array_free(inlines, TRUE);
    } else {
        for (guint i = 0; i < n_children; i++)
            paint_walk(cr, entries[i].box, highlight);
    }
    g_flow_inlines = outer_inlines;''')

for path, updated in [(engine_path, engine), (layout_path, layout), (css_path, css),
                      (paint_path, paint), (images_path, images)]:
    path.write_text(updated)
