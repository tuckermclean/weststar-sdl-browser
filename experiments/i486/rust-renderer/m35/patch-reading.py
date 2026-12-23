"""Apply the device-pixel reading mode to the generated browser engine."""
from pathlib import Path
import sys


def edit(path, old, new, count=1):
    text = path.read_text()
    if text.count(old) != count:
        raise ValueError(f'{path}: expected {count} occurrences of {old!r}')
    path.write_text(text.replace(old, new))


engine, css, layout = map(Path, sys.argv[1:])
edit(engine, '    double zoom;', '    int zoom;')
edit(engine, '''    for (unsigned i = 0; i < d->risk_count; i++) {
        d->risks[i].top = (int)floor(d->risks[i].top * d->zoom);
        d->risks[i].bottom = (int)ceil(d->risks[i].bottom * d->zoom);
    }
''', '')
for old, new in [
    ('ceil(right * d->zoom)', 'ceil(right)'),
    ('ceil(bottom * d->zoom)', 'ceil(bottom)'),
    ('''    d->zoom = zoom / 100.0;
    d->layout_width = MAX(1, (int)lround(w / d->zoom));
    d->layout_height = MAX(1, (int)lround(h / d->zoom));''',
     '''    extern void m35_set_reading_scale(int);
    d->zoom = zoom;
    d->layout_width = w;
    d->layout_height = h;
    m35_set_reading_scale(zoom);'''),
    ('        if (d->zoom != 1.0) gfx_scale(g,d->zoom,d->zoom);\n', ''),
    ('d->scroll_x/d->zoom,scroll/d->zoom', 'd->scroll_x,scroll'),
    ('(x+d->scroll_x)/d->zoom,(y+scroll)/d->zoom', 'x+d->scroll_x,y+scroll'),
    ('d->doc_height,y*d->zoom', 'd->doc_height,y'),
    ('d->scroll_x / d->zoom, scroll / d->zoom', 'd->scroll_x, scroll'),
    ('(x + d->scroll_x) / d->zoom', 'x + d->scroll_x'),
    ('(y + scroll) / d->zoom', 'y + scroll'),
    ('box->scroll_x + dx / d->zoom', 'box->scroll_x + dx'),
    ('box->scroll_y + dy / d->zoom', 'box->scroll_y + dy'),
]:
    edit(engine, old, new)

edit(engine, 'int m32_resize(m13_doc *d, int w, int h, int zoom)', '''static int m19_find_box_y(const ns_box *, const ns_node *, double, double *, unsigned);

static gboolean reading_node_y(const ns_box *root, const ns_node *node, double *y)
{
    return (m19_find_box_y(root, node, 0, y, 0) ||
            ns_box_inline_rect_for_dom(root, node, NULL, y, NULL, NULL)) &&
           isfinite(*y);
}

int m32_resize(m13_doc *d, int w, int h, int zoom, int *scroll)''')
edit(engine, '''    clear_scroll_cache(d);
    set_view_size(d,w,h,zoom);''', '''    const ns_node *anchor = NULL;
    double old_y = 0;
    if (d->root && *scroll > 0 && d->zoom != zoom) {
        int xs[] = {d->width / 2, d->width / 4, d->width * 3 / 4};
        for (unsigned i = 0; i < G_N_ELEMENTS(xs) && !anchor; ++i) {
            const ns_node *node = ns_box_hit_dom(d->root, xs[i] + d->scroll_x, *scroll + 12);
            if (node && !ns_node_is_tag(node, NS_TAG_HTML) &&
                !ns_node_is_tag(node, NS_TAG_BODY) &&
                reading_node_y(d->root, node, &old_y) && fabs(old_y - *scroll) < 64)
                anchor = node;
        }
    }
    clear_scroll_cache(d);
    set_view_size(d,w,h,zoom);''')
edit(engine, '''    d->layout_sheets = sheets;
    return m30_relayout_images(d);''', '''    d->layout_sheets = sheets;
    if (!m30_relayout_images(d)) return 0;
    double new_y;
    if (anchor && reading_node_y(d->root, anchor, &new_y))
        *scroll = (int)CLAMP(*scroll + new_y - old_y, 0, d->doc_height);
    return 1;''')

edit(css, 'static double\nresolve_font_size_px', '''static double reading_scale = 1.0;
static ns_css_value *ns_css_value_cow(ns_style *, int);

void m35_set_reading_scale(int percent)
{
    reading_scale = percent / 100.0;
}

double m35_reading_scale(void)
{
    return reading_scale;
}

/* Scale only declarations before the cascade copies computed inherited
 * values. Relative lengths will already derive from the enlarged font. */
static void
reading_scale_declaration(ns_style *style, ns_css_prop property)
{
    const ns_css_value *value = ns_style_get(style, property);
    if (reading_scale == 1 || !value) return;
    if (value->kind == NS_CSS_V_LENGTH &&
        (value->u.length.unit == NS_CSS_UNIT_PX ||
         (property == NS_CSS_FONT_SIZE && value->u.length.unit == NS_CSS_UNIT_NUMBER))) {
        ns_css_value_cow(style, property)->u.length.v *= reading_scale;
    } else if (value->kind == NS_CSS_V_CALC) {
        ns_css_value *copy = ns_css_value_cow(style, property);
        copy->u.calc[0].px *= reading_scale;
        for (int i = 0; i < copy->u.calc[0].n_args && i < 4; ++i)
            copy->u.calc[0].args[i].px *= reading_scale;
    }
}

static double
resolve_font_size_px''')
edit(css, 'double parent_px = 16;', 'double parent_px = 16 * reading_scale;', count=2)
edit(css, 'double font_rem_px = root_px > 0 ? root_px : 16.0;',
     'double font_rem_px = root_px > 0 ? root_px : 16.0 * reading_scale;')
edit(css, 'parent_style ? my_font_px : 16.0);',
     'parent_style ? my_font_px : 16.0 * reading_scale);')
edit(css, 'double root_font_px = *root_px > 0 ? *root_px : 16.0;',
     'double root_font_px = *root_px > 0 ? *root_px : 16.0 * reading_scale;')
edit(css, '    gboolean explicit_initial[NS_CSS_PROP_COUNT] = {0};', '''    reading_scale_declaration(out, NS_CSS_FONT_SIZE);
    reading_scale_declaration(out, NS_CSS_LINE_HEIGHT);
    gboolean explicit_initial[NS_CSS_PROP_COUNT] = {0};''')
edit(css, '            explicit_initial[i] = TRUE;', '''            if (i == NS_CSS_FONT_SIZE || i == NS_CSS_LINE_HEIGHT)
                reading_scale_declaration(out, i);
            explicit_initial[i] = TRUE;''')
edit(layout, '    gboolean ratio_only = box->media && box->media->intrinsic_ratio_only;', '''    /* Intrinsic image sizes follow the reading scale. When the author
     * sizes either axis, use that size and the original aspect ratio. */
    if (box->dom && ns_node_is_tag(box->dom, NS_TAG_IMG) &&
        w < 0 && h < 0 && !declared_size && nat_w > 0 && nat_h > 0) {
        extern double m35_reading_scale(void);
        double scale = m35_reading_scale();
        nat_w *= scale;
        nat_h *= scale;
    }
    gboolean ratio_only = box->media && box->media->intrinsic_ratio_only;''')
