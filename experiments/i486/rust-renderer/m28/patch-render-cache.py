"""Replace the two edge rings with a reclaimable document-band cache."""
from pathlib import Path
import sys

engine = Path(sys.argv[1])
source = engine.read_text()


def edit(old, new, count=1):
    global source
    if source.count(old) != count:
        raise SystemExit(f"{engine}: expected {count} occurrences of {old!r}")
    source = source.replace(old, new)


edit("#define SCROLL_CACHE_ROWS 64\n", "")
edit("layout_width,layout_height,scroll_x,cache_rows", "layout_width,layout_height,scroll_x")
edit("""    uint8_t *scroll_pixels;
    int scroll_keys[2][SCROLL_CACHE_ROWS];
    int scroll_origins[2][SCROLL_CACHE_ROWS];""",
     """    struct cache_band *render_cache;
    size_t cache_bytes, cache_limit;""")
start = source.index("static void clear_scroll_cache(")
end = source.index("void ns_image_cache_begin_generation(", start)
source = source[:start] + """static void clear_scroll_cache(m13_doc *);
static void invalidate_scroll_image(m13_doc *, const struct image_entry *);

""" + source[end:]
edit("    if (d->scroll_pixels)\n        clear_scroll_cache(d);", "    clear_scroll_cache(d);")
edit("    d->cache_rows = MIN(SCROLL_CACHE_ROWS, (800 * SCROLL_CACHE_ROWS) / w);\n", "")
edit("    free(d->scroll_pixels);\n    d->scroll_pixels = NULL;", "    clear_scroll_cache(d);")
edit("    free(d->scroll_pixels);", "    clear_scroll_cache(d);")

start = source.index("/* Cache only document-anchored rows.")
end = source.index("static int paint(", start)
source = (source[:start] + Path(__file__).with_name("render-cache.inc").read_text()
          + "\n" + source[end:])
edit("""    int exposed_top = 0, exposed_bottom = 0;
    uint8_t restored_rows[MAX_H] = {0};""", """    const size_t stride = (size_t)d->width * 3;
    uint8_t restored_rows[MAX_H] = {0};
    if (pending && d->scroll_reuse && prior_view >= 0 && scroll != prior_view &&
        !d->reset_view && !image_damage && d->cache_limit) {
        int delta = CLAMP(scroll - prior_view, -h, h);
        // Protect bands in the destination while admitting departing rows.
        remember_scroll_rows(d, prior_view, scroll, delta < 0 ? h + delta : 0,
                             delta > 0 ? delta : h, rgb, dirty, stride);
    }""")
start = source.index("        size_t stride=(size_t)d->width*3;\n        if (pending) {")
end = source.index("        if (previous < 0)", start)
source = source[:start] + source[end:]
start = source.index("        if (pending)\n            restore_scroll_rows")
end = source.index("        /* Local content", start)
source = source[:start] + source[end:]
edit("""    }else mark_rows(dirty,h,0,h,0);
    int painted""", """    }else mark_rows(dirty,h,0,h,0);
    int restored = 0;
    if (pending && d->scroll_reuse && !image_damage && scroll != prior_view) {
        restored = restore_scroll_rows(d, scroll, rgb, dirty, restored_rows, stride);
        for (unsigned i = 0; i < d->risk_count; ++i)
            mark_rows(dirty,h,d->risks[i].top-scroll,d->risks[i].bottom-scroll,1);
    }
    int painted""")
start = source.index("    // Publish cached rows")
end = source.index("    ns_paint_set_js", start)
source = source[:start] + """    if (restored && d->profile)
        fprintf(stderr,"M31 SCROLL_CACHE y=%d rows=%d\\n", scroll, restored);
    // Include restored rows in the completed frame's damage, even when
    // an entirely cached viewport requires zero raster work.
    for (int top = 0; band && top < h;) {
        if (!restored_rows[top] || dirty[top]) { ++top; continue; }
        int end = top + 1;
        while (end < h && restored_rows[end] && !dirty[end]) ++end;
        if (!band(ctx, rgb, len, top, end - top)) return -2;
        top = end;
    }
""" + source[end:]
engine.write_text(source)
