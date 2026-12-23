extern int m35_text_pixels(gfx_t *);
extern void m35_text_span(gfx_t *, int, int, int);

static int m35_fixed_glyph(gfx_t *g, const Run *run, unsigned c, double x, double y)
{
    if (run->font.family != FAMILY_MONO) return 0;
    if (c == ' ' || c == '\t' || c == 0xa0 || run->font.em <= 0) return 2;
    int idx = c >= 0x20 && c <= 0x7e ? (int)c - 0x20 :
              c >= 0xa0 && c <= 0xff ? (int)c - 0xa0 + 95 : -1;
    const uint8_t *source = idx < 0 ? NULL :
        (run->font.weight >= NS_PANGO_WEIGHT_BOLD ? bitmap_bold[idx] : bitmap_normal[idx]);
    int h = (run->font.em + U / 2) / U;
    int w = (h + 1) / 2;
    if (!h) return 2;
    if (source && h == 16 && run->font.style == NS_PANGO_STYLE_NORMAL)
        return m17_bitmap_fill(g, source, 8, 16, 1, floor(x + 0.5), floor(y + 0.5));

    /* The fixed face has one native strike. Keep the enlarged glyph binary,
     * applying the same shear as the existing synthetic italic. */
    int slanted = run->font.style != NS_PANGO_STYLE_NORMAL;
    int pad = slanted ? (h + 15) / 16 : 0;
    int full = w + 4 * pad;
    int stride = (full + 7) / 8;
    uint8_t bits[128 * 12] = {0};
    int columns[64];
    for (int col = 0; col < w; ++col) columns[col] = 7 - col * 8 / w;
    for (int row = 0; row < h; ++row) {
        int src_y = row * 16 / h;
        unsigned byte = source ? source[src_y] :
            (src_y == 1 || src_y == 14 ? 0x7e : src_y > 1 && src_y < 14 ? 0x42 : 0);
        int offset = slanted ? pad + (12 - src_y) * h / 80 : 0;
        for (int col = 0; col < w; ++col) {
            int dest = col + offset;
            if (byte & (1u << columns[col]))
                bits[row * stride + dest / 8] |= 128u >> (dest % 8);
        }
    }
    return m17_bitmap_fill(g, bits, full, h, 1,
                           floor(x + 0.5) - pad, floor(y + 0.5));
}

typedef struct {
    int x0, x1, y;
    uint16_t rgb[3], alpha;
    int colored, used;
} TextStripe;

static void stripe_draw(gfx_t *g, TextStripe *stripe)
{
    if (!stripe->used) return;
    if (stripe->colored) {
        gfx_save(g);
        gfx_set_source_rgba(g, stripe->rgb[0] / 65535., stripe->rgb[1] / 65535.,
                            stripe->rgb[2] / 65535., stripe->alpha / 65535.);
    }
    m35_text_span(g, stripe->x0, stripe->x1, stripe->y);
    if (stripe->colored) gfx_restore(g);
    stripe->used = 0;
}

static void stripe_extend(gfx_t *g, TextStripe *stripe, const Run *run,
                          int enabled, double x, double right, double y)
{
    int left = (int)floor(x + 0.5);
    int end = (int)floor(right + 0.5);
    int row = (int)floor(y + 0.5);
    if (stripe->used && (!enabled || stripe->y != row || stripe->x1 != left ||
        stripe->colored != run->fg || (run->fg && (stripe->alpha != run->alpha ||
        memcmp(stripe->rgb, run->rgb, sizeof stripe->rgb)))))
        stripe_draw(g, stripe);
    if (!enabled || end <= left) return;
    if (!stripe->used) {
        *stripe = (TextStripe){ .x0 = left, .y = row, .alpha = run->alpha,
                               .colored = run->fg, .used = 1 };
        memcpy(stripe->rgb, run->rgb, sizeof stripe->rgb);
    }
    stripe->x1 = end;
}
