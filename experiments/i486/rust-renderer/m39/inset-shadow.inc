static void ns_box_blur_a8(unsigned char *data, int w, int h, int stride, int radius);

static void
paint_inset_shadow_tile(gfx_t *cr, double x, double y, int w, int h,
                        double step, int radius, double hx, double hy,
                        double hw, double hh, corner_radii hole)
{
    /* Three box passes approximate a Gaussian. Supply the full support
     * of the filter and room for interpolation around every tile. */
    int pad = 3 * radius + 2;
    int mw = w + 2 * pad, mh = h + 2 * pad;
    double ox = x - pad * step, oy = y - pad * step;
    gfx_surface_t *mask = gfx_image_surface_create(GFX_FORMAT_A8, mw, mh);
    if (gfx_surface_status(mask) != GFX_STATUS_SUCCESS) {
        gfx_surface_destroy(mask);
        return;
    }
    gfx_t *mcr = gfx_create(mask);
    gfx_scale(mcr, 1.0 / step, 1.0 / step);
    gfx_set_source_rgba(mcr, 1, 1, 1, 1);
    rounded_rect_path(mcr, hx - ox, hy - oy, hw, hh, hole);
    gfx_fill(mcr);
    gfx_destroy(mcr);
    gfx_surface_flush(mask);
    unsigned char *data = gfx_image_surface_get_data(mask);
    int stride = gfx_image_surface_get_stride(mask);
    for (int pass = 0; pass < 3; pass++)
        ns_box_blur_a8(data, mw, mh, stride, radius);
    for (int iy = 0; iy < mh; iy++) {
        unsigned char *row = data + (gsize)iy * stride;
        for (int ix = 0; ix < mw; ix++)
            row[ix] = 255 - row[ix];
    }
    gfx_surface_mark_dirty(mask);

    gfx_save(cr);
    gfx_rectangle(cr, x, y, w * step, h * step);
    gfx_clip(cr);
    gfx_pattern_t *pattern = gfx_pattern_create_for_surface(mask);
    gfx_matrix_t m;
    gfx_matrix_init_scale(&m, 1.0 / step, 1.0 / step);
    gfx_matrix_translate(&m, -ox, -oy);
    gfx_pattern_set_matrix(pattern, &m);
    gfx_pattern_set_filter(pattern, GFX_FILTER_BILINEAR);
    gfx_mask(cr, pattern);
    gfx_pattern_destroy(pattern);
    gfx_restore(cr);
    gfx_surface_destroy(mask);
}

static void
paint_blurred_inset_shadow(gfx_t *cr, double blur, double hx, double hy,
                           double hw, double hh, corner_radii hole)
{
    double x0, y0, x1, y1;
    gfx_clip_extents(cr, &x0, &y0, &x1, &y1);
    if (x0 >= x1 || y0 >= y1) return;

    /* Use a page-aligned sampling grid so a partial repaint produces
     * the same coverage. Large, soft shadows need fewer samples. */
    double step = 1;
    while (blur / step > 16) step *= 2;
    int radius = MAX(1, (int)(blur / (2 * step) + 0.5));
    double reach = (3 * radius + 2) * step;
    double mx = 0, my = 0;
    for (int i = 0; i < 4; i++) {
        mx = MAX(mx, hole.x[i]);
        my = MAX(my, hole.y[i]);
    }
    mx += reach;
    my += reach;
    for (double y = floor(y0 / step) * step; y < y1; ) {
        int h = (int)MIN(192.0, ceil((y1 - y) / step));
        double bottom = y + h * step;
        for (double x = floor(x0 / step) * step; x < x1; ) {
            int w = (int)MIN(192.0, ceil((x1 - x) / step));
            double right = x + w * step;
            if (x < hx + mx || right > hx + hw - mx ||
                y < hy + my || bottom > hy + hh - my)
                paint_inset_shadow_tile(cr, x, y, w, h, step, radius, hx, hy, hw, hh, hole);
            x = right;
        }
        y = bottom;
    }
}

static void
paint_inset_box_shadow(gfx_t *cr, const ns_box *b, const ns_css_shadow *sh,
                       double x, double y, double w, double h, corner_radii clip)
{
    if (sh->a == 0) return;
    corner_radii_fit(&clip, w, h);
    const double inset_x[] = {b->border.left, b->border.right, b->border.right, b->border.left};
    const double inset_y[] = {b->border.top, b->border.top, b->border.bottom, b->border.bottom};
    for (int i = 0; i < 4; i++) {
        clip.x[i] = MAX(0.0, clip.x[i] - inset_x[i]);
        clip.y[i] = MAX(0.0, clip.y[i] - inset_y[i]);
    }
    x += b->border.left;
    y += b->border.top;
    w -= b->border.left + b->border.right;
    h -= b->border.top + b->border.bottom;
    if (w <= 0 || h <= 0) return;
    corner_radii_fit(&clip, w, h);

    double hx = x + sh->spread + sh->x, hy = y + sh->spread + sh->y;
    double hw = w - 2 * sh->spread, hh = h - 2 * sh->spread;
    corner_radii hole = clip;
    for (int i = 0; i < 4; i++) {
        if (hole.x[i] <= 0 || hole.y[i] <= 0) continue;
        hole.x[i] = MAX(0.0, hole.x[i] - sh->spread);
        hole.y[i] = MAX(0.0, hole.y[i] - sh->spread);
    }

    gfx_save(cr);
    gfx_set_source_rgba(cr, sh->r / 255.0, sh->g / 255.0, sh->b / 255.0, sh->a / 255.0);
    rounded_rect_path(cr, x, y, w, h, clip);
    if (hw <= 0 || hh <= 0) {
        gfx_fill(cr);
    } else {
        gfx_clip(cr);
        if (sh->blur >= 1 && isfinite(sh->blur)) {
            paint_blurred_inset_shadow(cr, sh->blur, hx, hy, hw, hh, hole);
        } else {
            gfx_rectangle(cr, x, y, w, h);
            rounded_rect_path(cr, hx, hy, hw, hh, hole);
            gfx_set_fill_rule(cr, GFX_FILL_RULE_EVEN_ODD);
            gfx_fill(cr);
        }
    }
    gfx_restore(cr);
}
