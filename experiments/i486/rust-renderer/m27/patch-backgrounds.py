"""Let clipped, paint-only CSS backgrounds use the viewport image queue."""
from pathlib import Path
import sys

engine, layout, paint = map(Path, sys.argv[1:4])


def edit(path, before, after):
    text = path.read_text()
    if text.count(before) != 1:
        raise SystemExit(f"{path}: expected one occurrence of {before!r}")
    path.write_text(text.replace(before, after))


edit(engine, "    gboolean defer_fixed_images;", """    gboolean defer_fixed_images;
    gboolean defer_backgrounds;""")
edit(engine, '''    active=d;d->width=w;d->height=h;d->cache.fetch=fetch;d->cache.ctx=ctx;
''', '''    d->cache.defer_backgrounds = d->cache.defer_fixed_images &&
        getenv("M27_DEFER_BACKGROUNDS") != NULL;
    active=d;d->width=w;d->height=h;d->cache.fetch=fetch;d->cache.ctx=ctx;
''')
edit(engine, '#include "../../experiments/i486/rust-renderer/m25/images.inc"', '''#include "../../experiments/i486/rust-renderer/m25/images.inc"

ns_image *
m27_background_image(ns_image_cache *cache, const char *key)
{
    if (cache->defer_backgrounds)
        return m25_image_placeholder(cache, key);
    return ns_image_cache_peek(cache, key);
}''')
edit(layout, "/* Resolves src against the base URL and peeks the image cache; borrowed result. */",
     "extern ns_image *m27_background_image(ns_image_cache *, const char *);\n\n"
     "/* Resolves src against the base URL and peeks the image cache; borrowed result. */")
edit(layout, "collect_peek_image(const char *src)", "collect_peek_image(const char *src, gboolean background)")
edit(layout, """    void *img = ns_image_cache_peek(g_image_cache_for_layout,
                                    abs ? abs : src);""",
     """    const char *key = abs ? abs : src;
    void *img = background ? m27_background_image(g_image_cache_for_layout, key)
                           : ns_image_cache_peek(g_image_cache_for_layout, key);""")
for attr in ("marker_image_src", "border_image_src"):
    edit(layout, f"collect_peek_image(m->{attr})", f"collect_peek_image(m->{attr}, FALSE)")
edit(layout, """        m->bg_image_src = g_strdup(mask->u.url);
        m->bg_image = collect_peek_image(m->bg_image_src);""",
     """        m->bg_image_src = g_strdup(mask->u.url);
        m->bg_image = collect_peek_image(m->bg_image_src, FALSE);""")
edit(layout, "g_ptr_array_add(m->bg_layer_images, collect_peek_image(src));",
     "g_ptr_array_add(m->bg_layer_images, collect_peek_image(src, !mask));")
edit(layout, """        m->bg_image = collect_peek_image(m->bg_image_src);
        break;""",
     """        m->bg_image = collect_peek_image(m->bg_image_src, !mask);
        break;""")

edit(paint, "extern void m25_image_visible(const ns_image *);\n\n", "")
edit(paint, "/* Paints a background image honoring repeat, size (cover/contain) and position, clipped. */",
     """extern void m25_image_visible(const ns_image *);

/* Paints a background image honoring repeat, size (cover/contain) and position, clipped. */""")
edit(paint, """    if (!img || !img->loaded || !img->texture) return;
    int iw = ns_texture_get_width(img->texture);
    int ih = ns_texture_get_height(img->texture);
    if (iw <= 0 || ih <= 0) return;
    gboolean tile_x = TRUE, tile_y = TRUE;""",
     """    if (!img) return;
    if (!img->loaded) {
        double x0, y0, x1, y1;
        gfx_clip_extents(cr, &x0, &y0, &x1, &y1);
        if (clip_w > 0 && clip_h > 0 && clip_x < x1 && clip_x + clip_w > x0 &&
            clip_y < y1 && clip_y + clip_h > y0)
            m25_image_visible(img);
        return;
    }
    if (!img->texture) return;
    int iw = ns_texture_get_width(img->texture);
    int ih = ns_texture_get_height(img->texture);
    if (iw <= 0 || ih <= 0) return;
    gboolean tile_x = TRUE, tile_y = TRUE;""")
