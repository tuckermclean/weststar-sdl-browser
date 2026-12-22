"""Allow the live painter to present before external image dimensions arrive."""
from pathlib import Path
import sys


def edit(path, old, new):
    source = path.read_text()
    if source.count(old) != 1:
        raise SystemExit(f"{path}: expected one occurrence of {old!r}")
    path.write_text(source.replace(old, new))


engine, images, layout = map(Path, sys.argv[1:4])
edit(engine, "    unsigned paint_bands;", """    unsigned paint_bands;
    gboolean affects_layout;
    gboolean untracked_paint;
    double expected_width, expected_height;""")
edit(engine, "    gboolean defer_backgrounds;", """    gboolean defer_backgrounds;
    gboolean defer_intrinsic;
    unsigned pending_intrinsic;
    gboolean layout_dirty;""")
edit(engine, "    GHashTable *styles;", """    GHashTable *styles;
    GPtrArray *layout_sheets;
    gboolean container_geometry;""")
edit(engine, "    entry->attempted = TRUE;", """    entry->attempted = TRUE;
    if (entry->affects_layout) {
        entry->affects_layout = FALSE;
        c->pending_intrinsic--;
    }""")
edit(engine, """    d->cache.defer_backgrounds = d->cache.defer_fixed_images &&
        getenv("M27_EAGER_BACKGROUNDS") == NULL;""", """    d->cache.defer_backgrounds = d->cache.defer_fixed_images &&
        getenv("M27_EAGER_BACKGROUNDS") == NULL;
    d->cache.defer_intrinsic = d->cache.defer_fixed_images &&
        getenv("M30_EAGER_INTRINSIC") == NULL;""")

edit(images, "ns_image *\nns_image_cache_peek(ns_image_cache *cache, const char *url)",
     "static ns_image *\nimage_cache_fetch_now(ns_image_cache *cache, const char *url)")
edit(images, "ns_image *\nm25_image_placeholder", """ns_image *
m30_intrinsic_image(ns_image_cache *cache, const char *url, double width, double height)
{
    if (!cache || !cache->defer_intrinsic || !url || g_str_has_prefix(url, "data:"))
        return image_cache_fetch_now(cache, url);
    struct image_entry *entry = image_cache_entry(cache, url);
    if (!entry) return NULL;
    if (entry->attempted) return entry->img.loaded ? &entry->img : NULL;
    if (!entry->affects_layout) {
        entry->affects_layout = TRUE;
        entry->expected_width = width;
        entry->expected_height = height;
        cache->pending_intrinsic++;
    } else if (entry->expected_width != width || entry->expected_height != height) {
        entry->expected_width = entry->expected_height = 0;
    }
    return &entry->img;
}

ns_image *
ns_image_cache_peek(ns_image_cache *cache, const char *url)
{
    return m30_intrinsic_image(cache, url, 0, 0);
}

ns_image *
m30_css_texture(ns_image_cache *cache, const char *url)
{
    if (!cache || !cache->defer_intrinsic || !url || g_str_has_prefix(url, "data:"))
        return image_cache_fetch_now(cache, url);
    struct image_entry *entry = image_cache_entry(cache, url);
    if (!entry) return NULL;
    if (entry->attempted) return entry->img.loaded ? &entry->img : NULL;
    entry->untracked_paint = TRUE;
    return &entry->img;
}

ns_image *
m25_image_placeholder""")
edit(engine, """    if (cache->defer_backgrounds)
        return m25_image_placeholder(cache, key);
    return ns_image_cache_peek(cache, key);""", """    if (cache->defer_backgrounds)
        return m25_image_placeholder(cache, key);
    return image_cache_fetch_now(cache, key);""")
edit(images, """    for (unsigned i = 0; i < document->cache.count; i++) {
        struct image_entry *entry = &document->cache.entries[i];
        if (entry->attempted || !entry->visible || entry->ticket)
            continue;
        entry->ticket = ++next_ticket;
        *url = entry->key;
        return entry->ticket;
    }""", """    for (unsigned pass = 0; pass < 2; pass++) {
        for (unsigned i = 0; i < document->cache.count; i++) {
            struct image_entry *entry = &document->cache.entries[i];
            if (entry->attempted || entry->ticket ||
                !(pass == 0 ? entry->visible : entry->affects_layout || entry->untracked_paint))
                continue;
            entry->ticket = ++next_ticket;
            *url = entry->key;
            return entry->ticket;
        }
    }""")
edit(images, """        gboolean visible = entry->visible;
        entry->visible = FALSE;""", """        gboolean visible = entry->visible;
        gboolean relayout = entry->affects_layout;
        entry->visible = FALSE;""")
edit(images, """        if (!visible || !stored)
            return 0;""", """        gboolean changed_size = relayout &&
            (!stored || stored->natural_width != entry->expected_width ||
                        stored->natural_height != entry->expected_height);
        if (changed_size) document->cache.layout_dirty = TRUE;
        // Visible replaced elements get their true size on arrival.
        // Offscreen size changes can share the next layout.
        if (document->cache.layout_dirty &&
            ((changed_size && visible) || (relayout && !document->cache.pending_intrinsic)))
            return -2;
        if (entry->untracked_paint && stored) return -1;
        if (!visible || !stored)
            return 0;""")
edit(layout, "extern ns_image *m25_image_placeholder(ns_image_cache *, const char *);",
     """extern ns_image *m25_image_placeholder(ns_image_cache *, const char *);
extern ns_image *m30_intrinsic_image(ns_image_cache *, const char *, double, double);""")
edit(layout, "                m->image = ns_image_cache_peek(g_image_cache_for_layout, key);",
     """                m->image = m30_intrinsic_image(g_image_cache_for_layout, key,
                    m->declared_image_size ? box->content_width * m->image_density : 0,
                    m->declared_image_size ? box->content_height * m->image_density : 0);""")
edit(layout, "extern ns_image *m27_background_image(ns_image_cache *, const char *);",
     """extern ns_image *m27_background_image(ns_image_cache *, const char *);
extern ns_image *m30_css_texture(ns_image_cache *, const char *);""")
edit(layout, "                           : ns_image_cache_peek(g_image_cache_for_layout, key);",
     "                           : m30_css_texture(g_image_cache_for_layout, key);")
edit(layout, "                    bg_image = ns_image_cache_peek(g_image_cache_for_layout,",
     "                    bg_image = m27_background_image(g_image_cache_for_layout,")
edit(layout, """    if (!m->declared_image_size && url && !m->image &&
        box->content_width <= 0 && box->content_height <= 0) {""", """    if (!m->declared_image_size && url && (!m->image || !((const ns_image *)m->image)->loaded) &&
        box->content_width <= 0 && box->content_height <= 0) {""")

edit(engine, """        if(!d->root||getenv("M22_NO_CQ")||(!candidate&&!ns_css_container_units_seen()))break;""",
     """        d->container_geometry = !getenv("M22_NO_CQ") &&
                                (candidate || ns_css_container_units_seen());
        if(!d->root||!d->container_geometry)break;""")
source = engine.read_text()
start = source.index("    for(guint i=0;i<sheets->len;i++){\n        ns_css_stylesheet *sh=",
                     source.index("m13_doc *m25_open("))
end = source.index("    w07_release_css_transients();", start)
free_sheets = source[start:end]
source = source[:start] + """    if (d->container_geometry && d->cache.pending_intrinsic)
        d->layout_sheets = sheets;
    else release_image_sheets(sheets);
""" + source[end:]
start = source.index("    d->scroll_reuse=scan_box(d,d->root,0,NULL,0,0);",
                     source.index("m13_doc *m25_open("))
end = source.index("    return d;\nfail:", start)
geometry = source[start:end].replace("ns_box_max_bottom(d->root,h)", "ns_box_max_bottom(d->root,d->height)")
geometry = geometry.replace("fmax(h,ceil(bottom))):h;", "fmax(d->height,ceil(bottom))):d->height;")
source = source[:start] + "    refresh_image_geometry(d);\n" + source[end:]
helpers = """static void release_image_sheets(GPtrArray *sheets)
{
    if (!sheets) return;
""" + free_sheets + """}

static void refresh_image_geometry(m13_doc *d)
{
    d->risk_count = d->local_effects = d->global_effects = 0;
""" + geometry + """}

int m30_relayout_images(m13_doc *d)
{
    if (!d || d != active || !d->root) return 0;
    d->cache.layout_dirty = FALSE;
    ns_box_free(d->root);
    d->root = NULL;
    if (d->layout_sheets) {
        g_hash_table_destroy(d->styles);
        d->styles = NULL;
        ns_css_relayout_enter();
        ns_css_style_element_cache_begin();
        m22_cascade_layout(d, d->layout_sheets, d->width);
        ns_css_relayout_leave();
        if (!d->cache.pending_intrinsic) {
            release_image_sheets(d->layout_sheets);
            d->layout_sheets = NULL;
        }
    } else {
        d->root = ns_layout_build(d->dom, d->styles, d->width, NULL, 0, 0, &d->cache, NULL);
    }
    if (!d->root || !d->styles) return 0;
    for (unsigned i = 0; i < d->cache.count; i++) {
        d->cache.entries[i].visible = FALSE;
        d->cache.entries[i].paint_bands = 0;
    }
    refresh_image_geometry(d);
    return 1;
}

"""
engine.write_text(source.replace("m13_doc *m25_open(", helpers + "m13_doc *m25_open(", 1))
edit(engine, "    if(d->dom)ns_node_free(d->dom);",
             "    if(d->dom)ns_node_free(d->dom);\n    release_image_sheets(d->layout_sheets);")
