"""Keep a bounded strip of previously painted RGB at each viewport edge."""
from pathlib import Path
import sys


def edit(old, new, path=None):
    path = path or engine
    text = path.read_text()
    if text.count(old) != 1:
        raise SystemExit(f"{path}: expected one occurrence of {old!r}")
    path.write_text(text.replace(old, new, 1))


engine, images = map(Path, sys.argv[1:3])
edit("#define BAND_H 128", """#define BAND_H 128
#define SCROLL_CACHE_ROWS 64""")
edit("    struct damage_span risks[MAX_RISK_SPANS];",
     """    struct damage_span risks[MAX_RISK_SPANS];
    uint8_t *scroll_pixels;
    int scroll_keys[2][SCROLL_CACHE_ROWS];
    int scroll_origins[2][SCROLL_CACHE_ROWS];
    int recording_top, recording_bottom;""")
edit("static m13_doc *active;", """static m13_doc *active;

static void clear_scroll_cache(m13_doc *d)
{
    for (int edge = 0; edge < 2; edge++)
        for (int slot = 0; slot < SCROLL_CACHE_ROWS; slot++)
            d->scroll_keys[edge][slot] = -1;
}""")
edit("    unsigned paint_bands;",
     "    unsigned paint_bands;\n    int painted_top, painted_bottom;")
edit("void ns_image_cache_begin_generation(ns_image_cache *c){(void)c;}",
     """static void invalidate_scroll_image(m13_doc *d, const struct image_entry *entry)
{
    if (!d || !d->scroll_pixels) return;
    if (entry->untracked_paint) {
        clear_scroll_cache(d);
        return;
    }
    int top = entry->painted_top, bottom = entry->painted_bottom;
    if (bottom <= top) return;
    for (unsigned i = 0; i < d->risk_count; i++) {
        struct damage_span span = d->risks[i];
        if (span.top < bottom && span.bottom > top) {
            top = MIN(top, span.top);
            bottom = MAX(bottom, span.bottom);
        }
    }
    for (int edge = 0; edge < 2; edge++) {
        for (int slot = 0; slot < SCROLL_CACHE_ROWS; slot++) {
            int row = d->scroll_keys[edge][slot];
            if (row >= top && row < bottom)
                d->scroll_keys[edge][slot] = -1;
        }
    }
}

void ns_image_cache_begin_generation(ns_image_cache *c){(void)c;}""")
edit("    im->bytes=pixels;im->loaded=TRUE;c->bytes+=pixels;",
     """    im->bytes=pixels;im->loaded=TRUE;c->bytes+=pixels;
    invalidate_scroll_image(active, entry);""")
edit("""            if (entry->visible)
                entry->paint_bands |= active->recording_band;""",
     """            if (entry->visible) {
                entry->paint_bands |= active->recording_band;
                // Remember every document band in which the placeholder was
                // painted, even after it has left the current viewport.
                if (active->recording_band) {
                    if (entry->painted_top == entry->painted_bottom)
                        entry->painted_top = active->recording_top;
                    else
                        entry->painted_top = MIN(entry->painted_top, active->recording_top);
                    entry->painted_bottom = MAX(entry->painted_bottom, active->recording_bottom);
                }
            }""", images)
edit("        d->cache.entries[i].paint_bands = 0;",
     """        d->cache.entries[i].paint_bands = 0;
        d->cache.entries[i].painted_top = d->cache.entries[i].painted_bottom = 0;""")
edit("        d->recording_band = 1u << (top / BAND_H);",
     """        d->recording_band = 1u << (top / BAND_H);
        d->recording_top = scroll + top;
        d->recording_bottom = scroll + last;""")
edit("    d->cache.layout_dirty = FALSE;", """    d->cache.layout_dirty = FALSE;
    if (d->scroll_pixels)
        clear_scroll_cache(d);""")
edit("    active=NULL;free(d);", """    free(d->scroll_pixels);
    active=NULL;free(d);""")
edit("static int paint(m13_doc *d,int scroll,int previous,uint8_t *rgb,size_t len,",
     """/* Cache only document-anchored rows. Use separate rings for the top and
 * bottom edges so saving outgoing lines cannot evict the returning lines. */
static gboolean row_has_local_effect(const m13_doc *d, int row)
{
    for (unsigned i = 0; i < d->risk_count; i++)
        if (row >= d->risks[i].top && row < d->risks[i].bottom)
            return TRUE;
    return FALSE;
}

static void remember_scroll_rows(m13_doc *d, int scroll, int top, int bottom, int edge,
                                 const uint8_t *rgb, const uint8_t *dirty, size_t stride)
{
    if (!d->scroll_pixels) {
        d->scroll_pixels = malloc(2 * SCROLL_CACHE_ROWS * stride);
        if (!d->scroll_pixels) return;
        clear_scroll_cache(d);
    }
    for (int y = top; y < bottom; y++) {
        int row = scroll + y;
        if (dirty[y]) continue;
        int slot = row % SCROLL_CACHE_ROWS;
        d->scroll_keys[edge][slot] = row;
        // Composited rows are reusable for preview only at the exact
        // scroll position that produced them.
        d->scroll_origins[edge][slot] = row_has_local_effect(d, row) ? scroll : -1;
        memcpy(d->scroll_pixels + (edge * SCROLL_CACHE_ROWS + slot) * stride,
               rgb + y * stride, stride);
    }
}

static void restore_scroll_rows(const m13_doc *d, int scroll, int top, int bottom, int edge,
                                uint8_t *rgb, uint8_t *dirty, uint8_t *restored,
                                size_t stride, gboolean preview_only)
{
    if (!d->scroll_pixels) return;
    for (int y = top; y < bottom; y++) {
        int row = scroll + y;
        int slot = row % SCROLL_CACHE_ROWS;
        int origin = d->scroll_origins[edge][slot];
        if (d->scroll_keys[edge][slot] != row || (origin >= 0 && origin != scroll))
            continue;
        memcpy(rgb + y * stride,
               d->scroll_pixels + (edge * SCROLL_CACHE_ROWS + slot) * stride, stride);
        restored[y] = 1;
        if (!preview_only && origin < 0)
            dirty[y] = 0;
    }
}

static int paint(m13_doc *d,int scroll,int previous,uint8_t *rgb,size_t len,""")
edit("    previous = m25_prepare_paint(d, scroll, previous);",
     """    int prior_view = previous;
    previous = m25_prepare_paint(d, scroll, previous);""")
edit("    } else if(can_shift_pixels(d, scroll, previous)){\n        int delta=scroll-previous;",
     "    } else if(can_shift_pixels(d, scroll, prior_view)){\n        int delta=scroll-prior_view;")
edit("    int h=d->height;\n    if (image_damage != 0)", """    int h=d->height;
    int exposed_top = 0, exposed_bottom = 0;
    uint8_t restored_rows[MAX_H] = {0};
    if (image_damage != 0)""")
edit("""        if(delta>0){
            memmove(rgb,rgb+(size_t)delta*stride,(size_t)(h-delta)*stride);""", """        if (pending) {
            int outgoing_edge = delta > 0 ? 0 : 1;
            int outgoing_top = delta > 0 ? MAX(0, delta - SCROLL_CACHE_ROWS) : h + delta;
            int outgoing_bottom = delta > 0 ? delta : MIN(h, outgoing_top + SCROLL_CACHE_ROWS);
            remember_scroll_rows(d, prior_view, outgoing_top, outgoing_bottom, outgoing_edge,
                                 rgb, dirty, stride);
            exposed_top = delta > 0 ? h - delta : 0;
            exposed_bottom = delta > 0 ? h : -delta;
        }
        if (previous < 0) {
            mark_rows(dirty, h, 0, h, 0);
        } else if(delta>0){
            memmove(rgb,rgb+(size_t)delta*stride,(size_t)(h-delta)*stride);""")
edit("""        /* Local content is anchored to the document, including the clip of""",
     """        if (pending)
            restore_scroll_rows(d, scroll, exposed_top, exposed_bottom, delta > 0 ? 1 : 0,
                                rgb, dirty, restored_rows, stride, previous < 0);
        /* Local content is anchored to the document, including the clip of""")
edit("    if(d->profile)prep=now_us()-t0;", """    if(d->profile)prep=now_us()-t0;
    // Publish cached rows before spending time in the software painter.
    // The normal reference-band damage above still wins for local effects.
    int restored = 0;
    for (int top = exposed_top; band && top < exposed_bottom;) {
        if (!restored_rows[top]) {
            top++;
            continue;
        }
        int end = top + 1;
        while (end < exposed_bottom && restored_rows[end]) end++;
        if (!band(ctx, rgb, len, top, end - top)) return -2;
        restored += end - top;
        top = end;
    }
    if (restored && d->profile)
        fprintf(stderr,"M31 SCROLL_CACHE y=%d rows=%d\\n", scroll, restored);""")
