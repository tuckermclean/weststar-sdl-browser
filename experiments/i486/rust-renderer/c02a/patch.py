#!/usr/bin/env python3
"""Prepare independent experimental units against generated W07e2/T01 sources.
Every replacement is fail-closed on exact source anchors. No upstream edit.
"""
from pathlib import Path
import sys

def replace(s,a,b):
    if s.count(a)!=1:raise ValueError(f"anchor count {s.count(a)}: {a[:140]}")
    return s.replace(a,b)

def layout(s):
    # Preserve computed zero font size as an actual run, not a missing value.
    s=replace(s,"    double font_size_self = 0;","    double font_size_self = -1;")
    s=replace(s,"    gboolean fs_active = font_size_self > 0;","    gboolean fs_active = font_size_self >= 0;")
    # A flex parent already establishes a definite content height for its
    # stretched children. Grid row sizing must honor that used content size.
    s=replace(s,'''    if (row_basis <= 0 && (!hv_box || length_is_auto(hv_box)))
        row_basis = inset_sized_height(box);''','''    double assigned_cross = (!hv_box || length_is_auto(hv_box)) &&
                            box->definite_height > 0 ? box->definite_height : -1;
    if (assigned_cross >= 0)
        row_basis = assigned_cross;
    else if (row_basis <= 0 && (!hv_box || length_is_auto(hv_box)))
        row_basis = inset_sized_height(box);''')
    s=replace(s,'''    double total_extra = 0;
    {
        const ns_css_value *hv = box->style''','''    double total_extra = assigned_cross > measured ? assigned_cross - measured : 0;
    {
        const ns_css_value *hv = box->style''')
    # In a grid, stretching a nested formatting context is an assigned size,
    # not just a change to the outer box's height after children were laid out.
    # Record exact original horizontal available size for the second pass.
    s=replace(s,'''    GArray *item_heights = g_array_new(FALSE, FALSE, sizeof(double));''','''    GArray *item_heights = g_array_new(FALSE, FALSE, sizeof(double));
    GArray *item_layout_widths = g_array_new(FALSE, FALSE, sizeof(double));''')
    s=replace(s,'''        layout_box(c, item_w + c->margin.left + c->margin.right, child_inherited);
        g_pending_subgrid_cols = NULL;''','''        double item_layout_width = item_w + c->margin.left + c->margin.right;
        g_array_append_val(item_layout_widths, item_layout_width);
        layout_box(c, item_layout_width, child_inherited);
        g_pending_subgrid_cols = NULL;''')
    s=replace(s,'''            if (!i_has_h && c->kind == NS_BOX_BLOCK &&
                (free_h > 0.5 || (row_definite && span == 1 && free_h < -0.5)))
                c->content_height += free_h;''','''            if (!i_has_h && c->kind == NS_BOX_BLOCK && !mt_auto && !mb_auto &&
                !size_keyword_is_intrinsic(ihv) &&
                (free_h > 0.5 || (row_definite && span == 1 && free_h < -0.5))) {
                gboolean nested = c->first_child && (style_is_flex_container(c->style) ||
                    (style_is_grid_container(c->style) &&
                     !style_columns_are_subgrid(c->style) && !style_rows_are_subgrid(c->style)));
                if (nested) {
                    double target_h = flex_item_stretched_height(c, row_h, cw);
                    if (fabs(target_h - c->content_height) > 0.01) {
                        c->definite_height = target_h;
                        c->cb_height_override = row_h;
                        double sx = c->x, sy = c->y;
                        layout_box(c, g_array_index(item_layout_widths, double, j),
                                   child_inherited);
                        if (c->x != sx || c->y != sy)
                            shift_box_tree(c, sx - c->x, sy - c->y);
                    }
                    c->content_height = target_h;
                } else {
                    c->content_height += free_h;
                }
            }''')
    s=replace(s,'''    g_array_free(item_heights, TRUE);
    g_array_free(grid_rows, TRUE);''','''    g_array_free(item_heights, TRUE);
    g_array_free(item_layout_widths, TRUE);
    g_array_free(grid_rows, TRUE);''')
    # Bare fr means minmax(auto, fr); content_min is not just for auto tracks.
    # Explicit minmax(0, fr) must still allow shrinking.
    s=replace(s,'''                      double available_main, double *sizes)
{
    gboolean inflexible[NS_CSS_TRACKS_MAX] = {0};
    double base[NS_CSS_TRACKS_MAX] = {0};
    for (int i = 0; i < tr->n; i++)
        if (tr->tracks[i].kind == NS_CSS_TRACK_FR)
            base[i] = track_min_px(&tr->tracks[i], available_main);''','''                      double available_main, const double *content_min,
                      double *sizes)
{
    gboolean inflexible[NS_CSS_TRACKS_MAX] = {0};
    double base[NS_CSS_TRACKS_MAX] = {0};
    for (int i = 0; i < tr->n; i++) {
        const ns_css_track *t = &tr->tracks[i];
        if (t->kind != NS_CSS_TRACK_FR) continue;
        base[i] = track_min_px(t, available_main);
        if (content_min && (!t->has_min || track_is_intrinsic(t->min_kind)))
            base[i] = MAX(base[i], content_min[i]);
    }''')
    s=replace(s,'''    double fr_used = total_fr > 0
        ? grid_flex_track_sizes(tr, remaining, available_main, fr_sizes) : 0;''','''    double fr_used = grid_flex_track_sizes(tr, remaining, available_main,
                                           content_min, fr_sizes);''')
    # For auto minimums only, use the specified min or zero for scrollable
    # overflow, otherwise the measured min-content contribution. Fixed and
    # explicit intrinsic minimums keep existing sizing logic.
    s=replace(s,'''    for (int t = 0; t < n_cols; t++) {
        if (!track_is_intrinsic(cols->tracks[t].kind) &&
            !(cols->tracks[t].has_min &&
              track_is_intrinsic(cols->tracks[t].min_kind)))
            continue;''','''    for (int t = 0; t < n_cols; t++) {
        const ns_css_track *tk = &cols->tracks[t];
        gboolean fr_min = tk->kind == NS_CSS_TRACK_FR &&
            (!tk->has_min || track_is_intrinsic(tk->min_kind));
        gboolean auto_fr_min = fr_min &&
            (!tk->has_min || tk->min_kind == NS_CSS_TRACK_AUTO);
        if (!track_is_intrinsic(tk->kind) && !fr_min &&
            !(tk->has_min && track_is_intrinsic(tk->min_kind)))
            continue;''')
    s=replace(s,'''            grid_item_outer_widths(items->pdata[k], child_inherited, &mw, &nw);
            if (nw > avail) nw = avail;
            if (nw > col_content[t]) col_content[t] = nw;''','''            ns_box *item = items->pdata[k];
            grid_item_outer_widths(item, child_inherited, &mw, &nw);
            if (auto_fr_min && item->style) {
                const ns_css_value *mn = item->style->values[NS_CSS_MIN_WIDTH];
                const char *ov = overflow_axis_keyword(item->style, NS_CSS_OVERFLOW_X);
                ns_edges m = {0}, pd = {0}, bd = {0};
                edges_from_style(item->style, cw, &m, &pd, &bd);
                double pb = pd.left + pd.right + bd.left + bd.right;
                double extra = pb + m.left + m.right;
                if (mn && (mn->kind == NS_CSS_V_LENGTH || mn->kind == NS_CSS_V_CALC)) {
                    double explicit_min = length_resolve(mn, value_is_percent(mn) ? 0 : cw, 0);
                    if (flex_box_is_border_box(item)) explicit_min -= pb;
                    mw = MAX(explicit_min, 0) + extra;
                } else if (ov && strcmp(ov, "visible") != 0 && strcmp(ov, "clip") != 0) {
                    mw = extra;
                }
            } else if (fr_min && tk->has_min && tk->min_kind == NS_CSS_TRACK_MAX_CONTENT) {
                mw = nw;
            }
            if (nw > avail) nw = avail;
            if (nw > col_content[t]) col_content[t] = nw;''')
    return s

def text_adapter(s):
    # A font-desc with only variation axes set must not overwrite the base
    # face, style, size and weight with the adapter's initialized defaults.
    # Preserve full descriptions passed as layouts, merge explicitly set
    # fields when used as an attribute.
    s=replace(s,'''struct _PangoFontDescription { int em; NsPangoWeight weight; NsPangoStyle style; int family; };''','''enum { SET_EM=1, SET_WEIGHT=2, SET_STYLE=4, SET_FAMILY=8 };
struct _PangoFontDescription { int em; NsPangoWeight weight; NsPangoStyle style; int family; unsigned fields; };''')
    s=replace(s,"d->family=font_family(f);}","d->family=font_family(f);d->fields|=SET_FAMILY;}")
    s=replace(s,"d->style=s;}","d->style=s;d->fields|=SET_STYLE;}")
    s=replace(s,"d->weight=w;}","d->weight=w;d->fields|=SET_WEIGHT;}")
    s=replace(s,"d->em=safe_size(s);","d->em=safe_size(s);d->fields|=SET_EM;")
    s=replace(s,"if(str){d->family=font_family(str);","if(str){ns_pango_font_description_set_family(d,str);")
    s=replace(s,"case A_DESC:r.font=a->font;break;",'''case A_DESC:
            if(a->font.fields&SET_EM)r.font.em=a->font.em;
            if(a->font.fields&SET_WEIGHT)r.font.weight=a->font.weight;
            if(a->font.fields&SET_STYLE)r.font.style=a->font.style;
            if(a->font.fields&SET_FAMILY)r.font.family=a->font.family;
            break;''')
    return s

def texture(s):
    s=replace(s,"#include <string.h>","#include <string.h>\n#include <stdio.h>\n#include <sys/stat.h>")
    s=replace(s,"    guchar        *bgra;","    guchar        *bgra;\n    char          *raster_path;")
    s=replace(s,"        g_free(texture->bgra);","        g_free(texture->bgra);\n        g_free(texture->raster_path);")
    s=replace(s,"void\nns_texture_download(ns_texture *texture, guchar *dst, gsize dst_stride)\n{","gboolean c02a_texture_read(ns_texture *,guchar *,gsize);\nvoid\nns_texture_download(ns_texture *texture, guchar *dst, gsize dst_stride)\n{\n    if (texture && texture->raster_path) { (void)c02a_texture_read(texture,dst,dst_stride); return; }")
    return s+'''
/* Immutable host-decoded raster, metadata only until paint. The path is
 * already confined by the image-cache adapter. Keep the original 4 MiB cap. */
ns_texture *c02a_texture_file(const char *path, int w, int h)
{
    if (w<=0 || h<=0 || w>4096 || h>4096 ||
        (size_t)w*h*4 > 4u*1024u*1024u) return NULL;
    ns_texture *t=g_new0(ns_texture,1);
    t->ref_count=1;t->width=w;t->height=h;t->stride=(gsize)w*4;
    t->raster_path=g_strdup(path);
    return t;
}
gboolean c02a_texture_is_file(ns_texture *t){return t && t->raster_path;}
gboolean c02a_texture_read(ns_texture *t, guchar *dst, gsize dst_stride)
{
    if(!t || !dst)return FALSE;
    if(!t->raster_path){ns_texture_download(t,dst,dst_stride);return TRUE;}
    if(dst_stride<t->stride)return FALSE;
    FILE *f=fopen(t->raster_path,"rb");
    if(!f)return FALSE;
    guint32 dims[2];
    gboolean ok=fread(dims,sizeof(guint32),2,f)==2 &&
        dims[0]==(guint32)t->width && dims[1]==(guint32)t->height;
    for(int y=0;ok && y<t->height;++y)
        ok=fread(dst+(size_t)y*dst_stride,1,t->stride,f)==t->stride;
    if(ok)ok=fgetc(f)==EOF && !ferror(f);
    fclose(f);
    return ok;
}
'''

def paint(s):
    s=replace(s,'#include "image.h"','''#include "image.h"
extern gboolean c02a_texture_is_file(ns_texture *);
extern gboolean c02a_texture_read(ns_texture *,guchar *,gsize);''')
    s=replace(s,"    ns_texture_download(tex, dst, (gsize)dst_stride);",'''    if (!c02a_texture_read(tex, dst, (gsize)dst_stride)) {
        gfx_surface_destroy(surf);
        return NULL;
    }''')
    s=replace(s,'''    texture_surfaces *ts = ns_texture_get_user_data(tex);
    if (!ts) {''','''    /* One full decoded *file-backed surface* maximum in the cache. No
     * persistent decoded texture alongside it; read directly into surface.
     * gfx patterns own references, so eviction never invalidates a live
     * pattern. Other gfx scratch surfaces are outside this cache budget. */
    static ns_texture *last_file;
    if (c02a_texture_is_file(tex)) {
        if (last_file != tex) {
            if (last_file) {
                ns_texture_set_user_data(last_file, NULL, NULL);
                ns_texture_unref(last_file);
            }
            last_file = ns_texture_ref(tex);
        }
        texture_surfaces *old = ns_texture_get_user_data(tex);
        if (old && ((filter_kw && (!old->filtered || g_strcmp0(old->filter, filter_kw) != 0)) ||
                    (!filter_kw && !old->plain)))
            ns_texture_set_user_data(tex, NULL, NULL);
    }
    texture_surfaces *ts = ns_texture_get_user_data(tex);
    if (!ts) {''')
    s=replace(s,'''    gfx_surface_mark_dirty(surf);
    return surf;
}

/* Returns the texture's cached''','''    gfx_surface_mark_dirty(surf);
    if (c02a_texture_is_file(tex))
        fprintf(stderr,"C02A_RASTER paint %llu\\n",(unsigned long long)dst_stride*ih);
    return surf;
}

/* Returns the texture's cached''')
    # paint.c may have stdio transitively, include explicitly.
    s=replace(s,"#include <stdlib.h>","#include <stdlib.h>\n#include <stdio.h>")
    return s

if __name__=="__main__":
    mode,src,dst=sys.argv[1:];src=Path(src);dst=Path(dst)
    dst.write_text({"layout":layout,"text":text_adapter,"texture":texture,"paint":paint}[mode](src.read_text()))
