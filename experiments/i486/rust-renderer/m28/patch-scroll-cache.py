"""Keep a bounded strip of previously painted RGB at each viewport edge."""
from pathlib import Path
import sys


def edit(old, new):
    text = engine.read_text()
    if text.count(old) != 1:
        raise SystemExit(f"{engine}: expected one occurrence of {old!r}")
    engine.write_text(text.replace(old, new, 1))


engine = Path(sys.argv[1])
edit("#define BAND_H 128", """#define BAND_H 128
#define SCROLL_CACHE_ROWS 64""")
edit("    struct damage_span risks[MAX_RISK_SPANS];",
     """    struct damage_span risks[MAX_RISK_SPANS];
    uint8_t *scroll_pixels;
    int scroll_keys[2][SCROLL_CACHE_ROWS];""")
edit("static m13_doc *active;", """static m13_doc *active;

static void clear_scroll_cache(m13_doc *d)
{
    for (int edge = 0; edge < 2; edge++)
        for (int slot = 0; slot < SCROLL_CACHE_ROWS; slot++)
            d->scroll_keys[edge][slot] = -1;
}""")
edit("    entry->attempted = TRUE;", """    entry->attempted = TRUE;
    if (active && active->scroll_pixels)
        clear_scroll_cache(active);""")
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
        if (dirty[y] || row_has_local_effect(d, row)) continue;
        int slot = row % SCROLL_CACHE_ROWS;
        d->scroll_keys[edge][slot] = row;
        memcpy(d->scroll_pixels + (edge * SCROLL_CACHE_ROWS + slot) * stride,
               rgb + y * stride, stride);
    }
}

static void restore_scroll_rows(const m13_doc *d, int scroll, int top, int bottom, int edge,
                                uint8_t *rgb, uint8_t *dirty, size_t stride)
{
    if (!d->scroll_pixels) return;
    for (int y = top; y < bottom; y++) {
        int row = scroll + y;
        int slot = row % SCROLL_CACHE_ROWS;
        if (d->scroll_keys[edge][slot] != row) continue;
        memcpy(rgb + y * stride,
               d->scroll_pixels + (edge * SCROLL_CACHE_ROWS + slot) * stride, stride);
        dirty[y] = 0;
    }
}

static int paint(m13_doc *d,int scroll,int previous,uint8_t *rgb,size_t len,""")
edit("    int h=d->height;\n    if (image_damage != 0)", """    int h=d->height;
    int exposed_top = 0, exposed_bottom = 0;
    if (image_damage != 0)""")
edit("""        if(delta>0){
            memmove(rgb,rgb+(size_t)delta*stride,(size_t)(h-delta)*stride);""", """        if (pending) {
            int outgoing_edge = delta > 0 ? 0 : 1;
            int outgoing_top = delta > 0 ? MAX(0, delta - SCROLL_CACHE_ROWS) : h + delta;
            int outgoing_bottom = delta > 0 ? delta : MIN(h, outgoing_top + SCROLL_CACHE_ROWS);
            remember_scroll_rows(d, previous, outgoing_top, outgoing_bottom, outgoing_edge,
                                 rgb, dirty, stride);
            exposed_top = delta > 0 ? h - delta : 0;
            exposed_bottom = delta > 0 ? h : -delta;
        }
        if(delta>0){
            memmove(rgb,rgb+(size_t)delta*stride,(size_t)(h-delta)*stride);""")
edit("""        /* Local content is anchored to the document, including the clip of""",
     """        if (pending)
            restore_scroll_rows(d, scroll, exposed_top, exposed_bottom, delta > 0 ? 1 : 0,
                                rgb, dirty, stride);
        /* Local content is anchored to the document, including the clip of""")
edit("    if(d->profile)prep=now_us()-t0;", """    if(d->profile)prep=now_us()-t0;
    // Publish cached rows before spending time in the software painter.
    // The normal reference-band damage above still wins for local effects.
    int restored = 0;
    for (int top = exposed_top; band && top < exposed_bottom;) {
        if (dirty[top]) {
            top++;
            continue;
        }
        int end = top + 1;
        while (end < exposed_bottom && !dirty[end]) end++;
        if (!band(ctx, rgb, len, top, end - top)) return -2;
        restored += end - top;
        top = end;
    }
    if (restored && d->profile)
        fprintf(stderr,"M31 SCROLL_CACHE y=%d rows=%d\\n", scroll, restored);""")
