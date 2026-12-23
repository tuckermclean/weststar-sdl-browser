"""Extend the browser ABI with viewport scaling, scrolling and static forms."""
from pathlib import Path
import sys

engine, layout = map(Path, sys.argv[1:3])


def edit(path, old, new, count=1):
    source = path.read_text()
    if source.count(old) != count:
        raise SystemExit(f"{path}: expected {count} occurrences of {old!r}")
    path.write_text(source.replace(old, new))


edit(engine, "#include <float.h>", '#include <float.h>\n#include "forms.h"')
# An unsigned damage mask has 32 bands. A mask with bit 31 set is treated
# conservatively as full damage by the existing signed ABI.
edit(engine, "#define MAX_H 600", "#define MAX_H 4096")
edit(engine, "    int width,height,doc_height;", """    int width,height,doc_height,doc_width;
    int layout_width,layout_height,scroll_x,cache_rows;
    double zoom;
    gboolean nested_scroll, reset_view;
    ns_node *focused;
    size_t caret;
    char *base;""")
edit(engine, "2 * SCROLL_CACHE_ROWS * stride", "2 * d->cache_rows * stride")
edit(engine, "row % SCROLL_CACHE_ROWS", "row % d->cache_rows", count=2)
edit(engine, "edge * SCROLL_CACHE_ROWS + slot", "edge * d->cache_rows + slot", count=2)
edit(engine, "delta - SCROLL_CACHE_ROWS", "delta - d->cache_rows")
edit(engine, "outgoing_top + SCROLL_CACHE_ROWS", "outgoing_top + d->cache_rows")
edit(engine, "    if (!d->scroll_pixels) {\n        d->scroll_pixels = malloc", """    if (d->cache_rows == 0) return;
    if (!d->scroll_pixels) {
        d->scroll_pixels = malloc""")
edit(engine, '    fprintf(stderr,"M15 plan reuse=', '''    for (unsigned i = 0; i < d->risk_count; i++) {
        d->risks[i].top = (int)floor(d->risks[i].top * d->zoom);
        d->risks[i].bottom = (int)ceil(d->risks[i].bottom * d->zoom);
    }
    fprintf(stderr,"M15 plan reuse=''')
edit(engine, "    double bottom=ns_box_max_bottom(d->root,d->height);\n    d->doc_height=isfinite(bottom)?(int)fmin(20000,fmax(d->height,ceil(bottom))):d->height;",
     """    extern double m32_layout_right(const ns_box *, double, gboolean *);
    d->nested_scroll = FALSE;
    double right = m32_layout_right(d->root, d->layout_width, &d->nested_scroll);
    double bottom = ns_box_max_bottom(d->root, d->layout_height);
    d->doc_width = right <= d->layout_width + 0.5 ? d->width :
        (int)fmin(1000000, fmax(d->width, ceil(right * d->zoom)));
    d->doc_height = bottom <= d->layout_height + 0.5 ? d->height :
        (int)fmin(1000000, fmax(d->height, ceil(bottom * d->zoom)));""")
edit(engine, "m22_cascade_layout(d, d->layout_sheets, d->width);",
     "m22_cascade_layout(d, d->layout_sheets, d->layout_width);")
edit(engine, "ns_layout_build(d->dom,d->styles,w,NULL,0,0,&d->cache,NULL);",
     "ns_layout_build(d->dom,d->styles,w,d->focused,d->caret,d->caret,&d->cache,NULL);")
edit(engine, "ns_layout_build(d->dom, d->styles, d->width, NULL, 0, 0, &d->cache, NULL);",
     "ns_layout_build(d->dom, d->styles, d->layout_width, d->focused, d->caret, d->caret, &d->cache, NULL);")
edit(engine, "m13_doc *m25_open(const uint8_t *html,size_t len,int w,int h,const char *base,m13_fetch fetch,void *ctx,int defer_fixed_images){\n    if(active||!html||len>HTML_CAP||w<1||w>800||h<1||h>600||!fetch||!base)return NULL;",
     """static gboolean view_size_fits(int w, int h)
{
    return w > 0 && w <= 32767 && h > 0 && h <= MAX_H &&
           (uint64_t)w * h <= 3840 * 2160;
}

static void set_view_size(m13_doc *d, int w, int h, int zoom)
{
    d->width = w;
    d->height = h;
    d->zoom = zoom / 100.0;
    d->layout_width = MAX(1, (int)lround(w / d->zoom));
    d->layout_height = MAX(1, (int)lround(h / d->zoom));
    d->cache_rows = MIN(SCROLL_CACHE_ROWS, (800 * SCROLL_CACHE_ROWS) / w);
}

m13_doc *m32_open(const uint8_t *html,size_t len,int w,int h,const char *base,m13_fetch fetch,void *ctx,int defer_fixed_images,int zoom){
    if(active||!html||len>HTML_CAP||!view_size_fits(w,h)||!fetch||!base||zoom<50||zoom>200)return NULL;""")
edit(engine, "    active=d;d->width=w;d->height=h;d->cache.fetch=fetch;d->cache.ctx=ctx;",
     """    active=d;set_view_size(d,w,h,zoom);d->cache.fetch=fetch;d->cache.ctx=ctx;
    d->base=g_strdup(base);""")
edit(engine, "    ns_css_set_viewport(w,h);ns_paint_register_font_oracle();",
     "    ns_css_set_viewport(d->layout_width,d->layout_height);ns_paint_register_font_oracle();")
edit(engine, "    m22_cascade_layout(d,sheets,w);", "    m22_cascade_layout(d,sheets,d->layout_width);")
edit(engine, "int m13_height(const m13_doc *d)", """m13_doc *m25_open(const uint8_t *html,size_t len,int w,int h,const char *base,m13_fetch fetch,void *ctx,int defer_fixed_images){
    return m32_open(html,len,w,h,base,fetch,ctx,defer_fixed_images,100);
}

int m32_width(const m13_doc *d){return d?d->doc_width:0;}
int m32_nested(const m13_doc *d){return d && d->nested_scroll;}

int m32_resize(m13_doc *d, int w, int h, int zoom)
{
    if (!d || d != active || !view_size_fits(w,h) || zoom < 50 || zoom > 200)
        return 0;
    free(d->scroll_pixels);
    d->scroll_pixels = NULL;
    set_view_size(d,w,h,zoom);
    ns_css_set_viewport(d->layout_width,d->layout_height);
    GPtrArray *sheets = d->layout_sheets;
    if (!sheets) {
        sheets = g_ptr_array_new();
        collect(d,sheets,d->base);
    }
    d->layout_sheets = sheets;
    return m30_relayout_images(d);
}

int m32_pan(m13_doc *d, int x)
{
    if (!d || d != active) return 0;
    x = CLAMP(x, 0, d->doc_width - d->width);
    if (x != d->scroll_x) {
        d->scroll_x = x;
        clear_scroll_cache(d);
        d->reset_view = TRUE;
    }
    return x;
}

int m13_height(const m13_doc *d)""")
edit(engine, "    if (image_damage != 0) {", """    if (d->reset_view) {
        previous = prior_view = -1;
        d->reset_view = FALSE;
        for (unsigned i = 0; i < d->cache.count; i++) {
            d->cache.entries[i].visible = FALSE;
            d->cache.entries[i].paint_bands = 0;
        }
        image_damage = -1;
    }
    if (image_damage != 0) {""")
edit(engine, "        gfx_translate(g,0,-scroll);",
     """        gfx_translate(g,-d->scroll_x,-scroll);
        if (d->zoom != 1.0) gfx_scale(g,d->zoom,d->zoom);""")
edit(engine, "    ns_box_set_hit_viewport(0,scroll);", "    ns_box_set_hit_viewport(d->scroll_x/d->zoom,scroll/d->zoom);")
edit(engine, "const ns_node *target=ns_box_hit_dom(d->root,x,y+scroll);",
     "const ns_node *target=ns_box_hit_dom(d->root,(x+d->scroll_x)/d->zoom,(y+scroll)/d->zoom);")
edit(engine, "return isfinite(y)?clamp_scroll(d,(int)fmax(0,fmin(20000,y))):-1;",
     "return isfinite(y)?clamp_scroll(d,(int)fmax(0,fmin(d->doc_height,y*d->zoom))):-1;")
edit(engine, "    active=NULL;free(d);", "    g_free(d->base);\n    active=NULL;free(d);")
edit(layout, "double\nns_box_max_bottom", """static void
m32_right_walk(const ns_box *b, double dx, double *right, gboolean *nested,
               gboolean clipped, unsigned depth)
{
    if (!b || depth > 512 || ns_box_is_fixed(b)) return;
    double edge = b->x + b->margin.left + ns_box_border_width(b) + dx;
    if (!clipped && isfinite(edge)) *right = MAX(*right, edge);
    gboolean clips_children = box_clips_for_page_height(b);
    if (clips_children && b->scrolls && (b->scroll_max_x > 0 || b->scroll_max_y > 0))
        *nested = TRUE;
    clipped = clipped || clips_children;
    for (const ns_box *c = b->first_child; c; c = c->next_sibling)
        m32_right_walk(c, dx, right, nested, clipped, depth + 1);
    for (guint i = 0; b->inline_atomics && i < b->inline_atomics->len; ++i) {
        const ns_inline_atomic *a = &g_array_index(b->inline_atomics, ns_inline_atomic, i);
        if (a->box)
            m32_right_walk(a->box, dx + b->x + a->owner_offset_x - a->box->x,
                           right, nested, clipped, depth + 1);
    }
}

double
m32_layout_right(const ns_box *root, double width, gboolean *nested)
{
    m32_right_walk(root, 0, &width, nested, FALSE, 0);
    return width;
}

double
ns_box_max_bottom""")
with engine.open("a") as out:
    out.write('\n' + Path(__file__).with_name("browser-controls.inc").read_text())
