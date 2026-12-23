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

edit(engine, 'int m32_resize(m13_doc *d, int w, int h, int zoom)',
     Path(__file__).with_name('reading-anchor.inc').read_text() +
     '\nint m32_resize(m13_doc *d, int w, int h, int zoom, int *scroll)')
edit(engine, '''    clear_scroll_cache(d);
    set_view_size(d,w,h,zoom);''', '''    reading_anchor anchor = {0};
    if (d->zoom != zoom) anchor = reading_capture(d, *scroll);
    clear_scroll_cache(d);
    set_view_size(d,w,h,zoom);''')
edit(engine, '''    d->layout_sheets = sheets;
    return m30_relayout_images(d);''', '''    d->layout_sheets = sheets;
    if (!m30_relayout_images(d)) return 0;
    *scroll = reading_restore(d, anchor, *scroll);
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

# Scale winning fixed image lengths while their units are still known.
# HTML width/height for img already enter the cascade as presentational
# hints. Include the image bit in style sharing so an equally styled
# ordinary block never inherits the reader-specific sizing.
edit(css, '''cascade_for(GArray *matches, ns_style *out, const ns_style *parent_style,
            const ns_style *layout_parent, gboolean is_root, double root_px)''',
     '''cascade_for(GArray *matches, ns_style *out, const ns_style *parent_style,
            const ns_style *layout_parent, gboolean is_root, double root_px,
            gboolean reading_image)''')
edit(css, '    reading_scale_declaration(out, NS_CSS_LINE_HEIGHT);', '''    reading_scale_declaration(out, NS_CSS_LINE_HEIGHT);
    if (reading_image) {
        static const ns_css_prop dimensions[] = {
            NS_CSS_WIDTH, NS_CSS_HEIGHT, NS_CSS_MIN_WIDTH, NS_CSS_MIN_HEIGHT,
            NS_CSS_MAX_WIDTH, NS_CSS_MAX_HEIGHT,
        };
        for (guint i = 0; i < G_N_ELEMENTS(dimensions); ++i)
            reading_scale_declaration(out, dimensions[i]);
    }''')
edit(css, '        share_key_t probe;', '''        const guint8 reading_image = reading_scale != 1 &&
            (ns_node_is_tag(node, NS_TAG_IMG) || ns_node_is_tag(node, NS_TAG_SVG));
        share_key_t probe;''')
edit(css, '''                            var_matches, pending_matches, pe_g, n_pe);
            probe.data = g_share_scratch->data;''', '''                            var_matches, pending_matches, pe_g, n_pe);
            g_byte_array_append(g_share_scratch, &reading_image, sizeof reading_image);
            probe.data = g_share_scratch->data;''')
edit(css, 'node->parent->kind == NS_NODE_DOCUMENT, *root_px);',
     'node->parent->kind == NS_NODE_DOCUMENT, *root_px, reading_image);')
edit(css, '''                                ? s : NULL,
                            FALSE, *root_px);''', '''                                ? s : NULL,
                            FALSE, *root_px, FALSE);''')
edit(layout, '''        double w = css_w > 0 ? css_w : (size.has_width  ? size.width  : 0);
        double h = css_h > 0 ? css_h : (size.has_height ? size.height : 0);''',
     '''        extern double m35_reading_scale(void);
        double scale = m35_reading_scale();
        double w = css_w > 0 ? css_w : (size.has_width  ? size.width  * scale : 0);
        double h = css_h > 0 ? css_h : (size.has_height ? size.height * scale : 0);''')
