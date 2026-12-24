static int
horizontal_gradient(const gfx_source *src, int x1, int y1)
{
    const gfx_pattern_t *pat = src->pat;
    const gfx_matrix_t *m = &src->to_pattern;
    if (pat->type != GFX_PATTERN_LINEAR ||
        pat->p[1] != pat->p[3] || m->xy != 0)
        return 0;

    /* fetch_linear multiplies the transformed y distance by zero.
     * Its value must stay finite across the destination rectangle. */
    return isfinite(fabs(m->yx) * x1 + fabs(m->yy) * y1 +
                    fabs(m->y0) + fabs(pat->p[1]));
}

static int
opaque_row(const uint32_t *row, int width)
{
    for (int x = 0; x < width; x++)
        if ((row[x] >> 24) != 255) return 0;
    return 1;
}

/* These spans all have the same x range inside the clip box. Preserve
 * the source sampler's rounding, and composite the original coverage
 * and clip independently for each destination row. */
static void
draw_rows(drawer *d, int x0, int y0, int x1, int y1)
{
    if (x1 <= x0 || y1 <= y0) return;
    int width = x1 - x0;
    if (y1 - y0 > 1 && horizontal_gradient(&d->src, x1, y1)) {
        gfx_source_fetch(&d->src, y0, x0, width, d->srcbuf);
        d->source_row_ready = 1;

        if (d->alpha == 255 && !d->have_mask && (!d->clip || !d->clip->mask) &&
            d->t->format == GFX_FORMAT_ARGB32 &&
            (d->op == GFX_OPERATOR_SOURCE ||
             (d->op == GFX_OPERATOR_OVER && opaque_row(d->srcbuf, width)))) {
            for (int y = y0; y < y1; y++) {
                unsigned char *dst = d->t->data + (size_t)y * d->t->stride + (size_t)x0 * 4;
                memcpy(dst, d->srcbuf, (size_t)width * 4);
            }
            return;
        }
    }
    for (int y = y0; y < y1; y++)
        draw_span(d, y, x0, width, NULL);
}
