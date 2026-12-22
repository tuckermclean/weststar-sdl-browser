"""Track which paint bands contain each pending image."""
from pathlib import Path
import sys


engine, images = map(Path, sys.argv[1:3])


def edit(path, old, new):
    source = path.read_text()
    if source.count(old) != 1:
        raise SystemExit(f"{path}: expected one occurrence of {old!r}")
    path.write_text(source.replace(old, new))


edit(engine, "    gboolean visible;", "    gboolean visible;\n    unsigned paint_bands;")
edit(engine, "    unsigned risk_count,local_effects,global_effects;",
     "    unsigned risk_count,local_effects,global_effects;\n    unsigned recording_band;")
edit(engine, '#include "../../experiments/i486/rust-renderer/m25/images.inc"',
     '#include "images.inc"')
edit(engine, '''        (g_str_has_prefix(base, "https://") || g_str_has_prefix(base, "http://"));''',
     '''        (g_str_has_prefix(base, "https://") || g_str_has_prefix(base, "http://") ||
         g_str_has_prefix(base, "file://"));''')
edit(engine, '        getenv("M27_DEFER_BACKGROUNDS") != NULL;',
     '        getenv("M27_EAGER_BACKGROUNDS") == NULL;')
edit(images, "            entry->visible = !entry->attempted;",
     """            entry->visible = !entry->attempted;
            if (entry->visible)
                entry->paint_bands |= active->recording_band;""")
edit(images, "            entry->visible = FALSE;\n            previous = -1;",
     "            entry->visible = FALSE;\n            entry->paint_bands = 0;\n            previous = -1;")
edit(images, "        return visible && stored;",
     """        if (!visible || !stored)
            return 0;
        if (!document->scroll_reuse || !entry->paint_bands)
            return -1;
        return (int)entry->paint_bands;""")

clamp = """/* Called only after the completed band's temporary surface is destroyed."""
edit(engine, clamp, """static gboolean can_shift_pixels(const m13_doc *d, int scroll, int previous)
{
    return d->scroll_reuse && previous >= 0 && previous <= d->doc_height - d->height &&
           abs(scroll - previous) < d->height;
}

int m29_can_preview(const m13_doc *d)
{
    return d && d == active && d->scroll_reuse;
}

""" + clamp)

signature = """int m18_paint(m13_doc *d,int scroll,int previous,uint8_t *rgb,size_t len,int *paint_rows,m18_band_fn band,void *ctx){"""
edit(engine, signature, """static int paint(m13_doc *d,int scroll,int previous,uint8_t *rgb,size_t len,
                 int *paint_rows,m18_band_fn band,void *ctx,int image_damage){""")
edit(engine, """    if(previous>=0&&previous<=d->doc_height-h&&scroll==previous){""",
     """    if (image_damage != 0) {
        if (image_damage < 0) {
            mark_rows(dirty, h, 0, h, 0);
        } else {
            unsigned bands = (unsigned)image_damage;
            unsigned expanded;
            do {
                expanded = bands;
                for (unsigned i = 0; i < d->risk_count; i++) {
                    int lo = d->risks[i].top - scroll, hi = d->risks[i].bottom - scroll;
                    if (lo < 0) lo = 0;
                    if (hi > h) hi = h;
                    if (hi <= lo) continue;
                    unsigned span = 0;
                    for (int index = lo / BAND_H; index <= (hi - 1) / BAND_H; index++)
                        span |= 1u << index;
                    if (span & bands) expanded |= span;
                }
                if (expanded == bands) break;
                bands = expanded;
            } while (TRUE);
            for (int top = 0; top < h; top += BAND_H)
                if (bands & (1u << (top / BAND_H)))
                    mark_rows(dirty, h, top, top + BAND_H, 0);
        }
    } else if(previous>=0&&previous<=d->doc_height-h&&scroll==previous){""")
edit(engine, "    }\n    if(d->scroll_reuse&&previous>=0&&previous<=d->doc_height-h&&abs(scroll-previous)<h){",
     "    } else if(can_shift_pixels(d, scroll, previous)){")
edit(engine, "        ns_paint(g,d->root,NULL);",
     """        d->recording_band = 1u << (top / BAND_H);
        ns_paint(g,d->root,NULL);
        d->recording_band = 0;""")
mark = "int m13_paint(m13_doc *d,int scroll,int previous,uint8_t *rgb,size_t len,int *paint_rows){"
edit(engine, mark, """int m18_paint(m13_doc *d,int scroll,int previous,uint8_t *rgb,size_t len,
              int *paint_rows,m18_band_fn band,void *ctx){
    return paint(d,scroll,previous,rgb,len,paint_rows,band,ctx,0);
}

int m29_paint(m13_doc *d,int scroll,int previous,uint8_t *rgb,size_t len,
              int *paint_rows,m18_band_fn band,void *ctx,int damage,m29_keep_fn keep,uint8_t *pending)
{
    return paint(d,scroll,previous,rgb,len,paint_rows,band,ctx,damage,keep,pending);
}

""" + mark)

# Keep the normal reference bands and let an interactive paint stop before
# publishing a partial band. The painter still unwinds every CSS group.
edit(engine, "static int paint(m13_doc *d,int scroll,int previous,uint8_t *rgb,size_t len,",
     """typedef int (*m29_keep_fn)(void *);
static m29_keep_fn keep_painting;
static void *keep_context;

gboolean m29_paint_continue(void)
{
    return !keep_painting || keep_painting(keep_context);
}

static int paint(m13_doc *d,int scroll,int previous,uint8_t *rgb,size_t len,""")
edit(engine, "                 int *paint_rows,m18_band_fn band,void *ctx,int image_damage){",
     "                 int *paint_rows,m18_band_fn band,void *ctx,int image_damage,m29_keep_fn keep,uint8_t *pending){")
edit(engine, "    uint8_t dirty[MAX_H]={0};",
     """    uint8_t scratch_dirty[MAX_H] = {0};
    // An interactive caller keeps this mask with the RGB viewport. A row is
    // clean only after the relevant paint band completed.
    uint8_t *dirty = pending ? pending : scratch_dirty;""")
edit(engine, "        if(paint_rows)*paint_rows=0;return scroll;",
     "        /* Resume any rows left dirty by an interrupted paint at this position. */")
edit(engine, "            mark_rows(dirty,h,h-delta,h,0);",
     """            memmove(dirty, dirty + delta, (size_t)(h - delta));
            mark_rows(dirty,h,h-delta,h,0);""")
edit(engine, "            mark_rows(dirty,h,0,-delta,0);",
     """            memmove(dirty - delta, dirty, (size_t)(h + delta));
            mark_rows(dirty,h,0,-delta,0);""")
edit(engine, "        if(!dirty[top]){top++;continue;}",
     """        if (keep && !keep(ctx)) return -2;
        if(!dirty[top]){top++;continue;}""")
edit(engine, """        d->recording_band = 1u << (top / BAND_H);
        ns_paint(g,d->root,NULL);
        d->recording_band = 0;""",
     """        d->recording_band = 1u << (top / BAND_H);
        keep_painting = keep;
        keep_context = ctx;
        ns_paint(g,d->root,NULL);
        keep_painting = NULL;
        keep_context = NULL;
        d->recording_band = 0;
        if (keep && !keep(ctx)) {
            gfx_destroy(g);
            gfx_surface_destroy(s);
            return -2;
        }""")
edit(engine, "        if(band&&!band(ctx,rgb,len,top,rows))band=NULL;",
     """        if (band && !band(ctx,rgb,len,top,rows)) {
            if (keep) return -2;
            band = NULL;
        }
        memset(dirty + top, 0, (size_t)rows);""")
edit(engine, "return paint(d,scroll,previous,rgb,len,paint_rows,band,ctx,0);",
     "return paint(d,scroll,previous,rgb,len,paint_rows,band,ctx,0,NULL,NULL);")
painter = Path(sys.argv[3])
edit(painter, "/* Recursive painter: culling, stacking, transforms, opacity/blend groups, clips, scrollbars. */",
     """extern gboolean m29_paint_continue(void);

/* Recursive painter: culling, stacking, transforms, opacity/blend groups, clips, scrollbars. */""")
edit(painter, "    M16_SCOPE(WALK);\n    if (!b) return;",
     "    M16_SCOPE(WALK);\n    if (!b || !m29_paint_continue()) return;")
