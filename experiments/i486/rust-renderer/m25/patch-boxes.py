"""Queue only images independent of intrinsic size and reached during paint."""

import sys
from pathlib import Path

path = Path(sys.argv[1])
source = path.read_text()


def replace(old, new):
    global source
    if source.count(old) != 1:
        raise SystemExit(f"Expected one anchor: {old}")
    source = source.replace(old, new, 1)


if sys.argv[2] == "layout":
    replace("build_image_box(const ns_node *n)", """build_image_box(const ns_node *n, const ns_style *style)""")
    replace("ns_box *ib = build_image_box(n);", "ns_box *ib = build_image_box(n, s);")
    anchor = "/* Builds an image box: chosen URL/density, attr size (data-file-* ratio), else 200x150. */"
    replace(anchor, """extern ns_image *m25_image_placeholder(ns_image_cache *, const char *);

static gboolean
m25_has_fixed_dimensions(const ns_style *style)
{
    if (!style)
        return FALSE;
    const ns_css_value *width = ns_style_get(style, NS_CSS_WIDTH);
    const ns_css_value *height = ns_style_get(style, NS_CSS_HEIGHT);
    if (!width || width->kind != NS_CSS_V_LENGTH ||
        width->u.length.unit != NS_CSS_UNIT_PX || !(width->u.length.v > 0) ||
        !height || height->kind != NS_CSS_V_LENGTH ||
        height->u.length.unit != NS_CSS_UNIT_PX || !(height->u.length.v > 0))
        return FALSE;
    const ns_css_value *min_width = ns_style_get(style, NS_CSS_MIN_WIDTH);
    const ns_css_value *max_width = ns_style_get(style, NS_CSS_MAX_WIDTH);
    return (!min_width || min_width->kind != NS_CSS_V_KEYWORD ||
            ns_css_keyword_is(min_width, "auto")) &&
           (!max_width || max_width->kind != NS_CSS_V_KEYWORD ||
            ns_css_keyword_is(max_width, "none"));
}

""" + anchor)
    replace("""        if (!m->image)
            m->image = ns_image_cache_peek(g_image_cache_for_layout, key);
        g_free(abs);
    }
    if (!m->declared_image_size""", """        if (!m->image) {
            if (m25_has_fixed_dimensions(style))
                m->image = m25_image_placeholder(g_image_cache_for_layout, key);
            else
                m->image = ns_image_cache_peek(g_image_cache_for_layout, key);
        }
        g_free(abs);
    }
    if (!m->declared_image_size""")
else:
    anchor = "/* Paints an img: loaded texture, broken placeholder, or grey placeholder with alt text. */"
    replace(anchor, """extern void m25_image_visible(const ns_image *);

""" + anchor)
    replace("""    if (!img && b->media)
        img = b->media->image;
    gfx_save(cr);""", """    if (!img && b->media)
        img = b->media->image;
    if (img && !img->loaded && b->content_width > 0 && b->content_height > 0) {
        double left = b->x + b->margin.left + b->padding.left + b->border.left;
        double top = b->y + b->margin.top + b->padding.top + b->border.top;
        double x0, y0, x1, y1;
        gfx_clip_extents(cr, &x0, &y0, &x1, &y1);
        if (left < x1 && left + b->content_width > x0 &&
            top < y1 && top + b->content_height > y0)
            m25_image_visible(img);
    }
    gfx_save(cr);""")
path.write_text(source)
