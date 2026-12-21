/* SPDX-License-Identifier: GPL-3.0-or-later */
/* M17: native 1-bit PCF mask renderer. Appended to the exact W07e context
 * TU; no public gfx ABI changes, no allocations, no new pixel buffer. */
static int m17_translation(gfx_t *g, int *tx, int *ty)
{
    if (!usable(g) || g->gs->op != GFX_OPERATOR_OVER) return 0;
    const gfx_matrix_t *m = &g->gs->ctm, *d = &g->gs->dev;
    if (m->xx != 1 || m->yy != 1 || m->xy != 0 || m->yx != 0 ||
        d->xx != 1 || d->yy != 1 || d->xy != 0 || d->yx != 0) return 0;
    /* Restrict each translation to whole pixels as well as the sum. This
     * matches gfx_rectangle's user->device->target mapping exactly. */
    double x = m->x0 + d->x0, y = m->y0 + d->y0;
    if (!(m->x0 >= -1000000 && m->x0 <= 1000000 &&
          m->y0 >= -1000000 && m->y0 <= 1000000 &&
          d->x0 >= -1000000 && d->x0 <= 1000000 &&
          d->y0 >= -1000000 && d->y0 <= 1000000)) return 0;
    if (m->x0 != (int)m->x0 || m->y0 != (int)m->y0 ||
        d->x0 != (int)d->x0 || d->y0 != (int)d->y0) return 0;
    *tx = (int)x; *ty = (int)y;
    return 1;
}

/* The clip box is a superset even for nonrectangular masks. Return the
 * actual paint band's user-space y interval, not the CSS viewport. */
int m17_text_clip_y(gfx_t *g, double *top, double *bottom)
{
    int tx, ty, x0, y0, x1, y1;
    if (!m17_translation(g, &tx, &ty)) return 0;
    clip_box(g->gs, &x0, &y0, &x1, &y1);
    *top = y0 - (double)ty;
    *bottom = (x1 <= x0 || y1 <= y0) ? *top : y1 - (double)ty;
    return 1;
}

/* Returns 0 for unsupported state (caller MUST draw the old path), 1 for
 * blitted mask, 2 for clipped/empty mask. Glyph x/y is the rounded ink
 * origin, not the baseline. Bits are MSB-first, row-padded to bytes. */
int m17_bitmap_fill(gfx_t *g, const uint8_t *bits, int w, int h, int scale,
                    double x, double y)
{
    int tx, ty;
    if (!m17_translation(g, &tx, &ty) ||
        g->path.data.len != 0 || w < 0 || w > 255 || h < 0 || h > 255 ||
        scale < 1 || scale > 16) return 0;
    const gfx_pattern_t *p = g->gs->source;
    gfx_surface_t *t = g->gs->target;
    if (!p || p->type != GFX_PATTERN_SOLID || p->status != GFX_STATUS_SUCCESS ||
        t->format != GFX_FORMAT_ARGB32 || !t->data || t->owns_data == 2) return 0;
    if (!w || !h) return 2;
    if (!bits || !(x >= -1000000 && x <= 1000000 &&
                   y >= -1000000 && y <= 1000000) ||
        x != (int)x || y != (int)y) return 0;
    int ix = (int)x + tx, iy = (int)y + ty, x0, y0, x1, y1;
    clip_box(g->gs, &x0, &y0, &x1, &y1);
    if (x1 <= x0 || y1 <= y0 || ix >= x1 || ix+w*scale <= x0 ||
        iy >= y1 || iy+h*scale <= y0) return 2;
    int row0 = y0>iy ? (y0-iy)/scale : 0;
    int row1 = y1<iy+h*scale ? (y1-iy+scale-1)/scale : h;
    int col0 = x0>ix ? (x0-ix)/scale : 0;
    int col1 = x1<ix+w*scale ? (x1-ix+scale-1)/scale : w;
    int stride = (w+7)/8;
    uint32_t solid = gfx_pack(p->r*p->a, p->g*p->a, p->b*p->a, p->a);
    if (!solid) return 2; /* transparent OVER never modifies the target */
    const gfx_clipst *clip = g->gs->clip;
    t->opacity = 0;
    for (int row=row0; row<row1; row++) {
        const uint8_t *r = bits+(size_t)row*stride;
        int top=iy+row*scale, bot=top+scale;
        if (top<y0) top=y0;
        if (bot>y1) bot=y1;
        for (int col=col0; col<col1;) {
            if (!(r[col/8] & (128u>>(col%8)))) { col++; continue; }
            int a=col;
            while (col<col1 && (r[col/8] & (128u>>(col%8)))) col++;
            int lo=ix+a*scale, hi=ix+col*scale;
            if (lo<x0) lo=x0;
            if (hi>x1) hi=x1;
            if (lo>=hi) continue;
            for (int yy=top; yy<bot; yy++) {
                unsigned char *dst=t->data+(size_t)yy*t->stride+(size_t)lo*4;
                /* Full shape coverage: the existing compositing formula is
                 * exactly gfx_mul8(255, clip_coverage)==clip_coverage. */
                const uint8_t *cov=clip && clip->mask ?
                    clip->mask+(size_t)(yy-clip->y0)*(clip->x1-clip->x0)+(lo-clip->x0) : NULL;
                gfx_composite_solid(GFX_OPERATOR_OVER, GFX_FORMAT_ARGB32,
                                    dst, solid, cov, hi-lo);
            }
        }
    }
    return 1;
}
