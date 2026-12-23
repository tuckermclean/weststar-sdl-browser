/* For a small A8 mask sampled inside its bounds, interpolate only its
 * alpha. Do the vertical blend once per source column and use the
 * sampler's existing 1/256 weights without a float operation per pixel. */
static int
fetch_bilinear_a8_axis(const gfx_surface_t *s, const gfx_matrix_t *m,
                      int x, int y, int len, uint32_t *out)
{
    if (s->format != GFX_FORMAT_A8 || s->width > 256 ||
        m->xy || m->yx || len <= 0)
        return 0;
    double increment = m->xx * 65536.0;
    if (!(increment >= 1 && increment <= 65536))
        return 0;
    unsigned step = (unsigned)increment;
    if (step != increment) return 0;

    double u = m->xx * (x + 0.5) + m->x0 - 0.5;
    double v = m->yy * (y + 0.5) + m->y0 - 0.5;
    double end = u + (len - 1) * m->xx;
    if (!(u >= 0 && end < s->width - 1 && v >= 0 && v < s->height - 1 &&
          v < 65536))
        return 0;
    unsigned pos = (unsigned)(u * 65536.0 + 128);
    unsigned last = (pos + (unsigned)(len - 1) * step) >> 16;
    unsigned row = (unsigned)(v * 256.0 + 0.5);
    unsigned iy = row >> 8;
    if (last + 1 >= (unsigned)s->width || iy + 1 >= (unsigned)s->height)
        return 0;

    const uint8_t *top = s->data + (size_t)iy * s->stride;
    const uint8_t *bottom = top + s->stride;
    unsigned fy = row & 255;
    uint16_t coverage[256];
    for (unsigned ix = pos >> 16; ix <= last + 1; ix++)
        coverage[ix] = top[ix] * (256 - fy) + bottom[ix] * fy;
    for (int i = 0; i < len; i++, pos += step) {
        unsigned ix = pos >> 16, fx = (pos >> 8) & 255;
        unsigned alpha = coverage[ix] * (256 - fx) + coverage[ix + 1] * fx;
        out[i] = ((alpha + 32768) >> 16) << 24;
    }
    return 1;
}
