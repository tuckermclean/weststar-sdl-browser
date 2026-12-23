"""Add hard-edge SVG spans and a one-sample axis-aligned image scaler."""
from pathlib import Path
import sys

raster, context, svg, pattern = map(Path, sys.argv[1:])


def edit(path, old, new, count=1):
    source = path.read_text()
    if source.count(old) != count:
        raise ValueError(f'{path}: expected {count} occurrences of {old!r}')
    path.write_text(source.replace(old, new))


marker = 'void\ngfx_rasterize('
edit(raster, marker, Path(__file__).with_name('hard-edges.inc').read_text() + '\n' + marker)
edit(raster, '''    int width = x1 - x0;

    edge_list l;''', '''    int width = x1 - x0;
    if (aa == GFX_ANTIALIAS_NONE &&
        raster_hard_edges(poly, rule, x0, y0, x1, y1, span, closure))
        return;

    edge_list l;''')
edit(context, '''    memcpy(m->mask + (size_t)(y - m->y0) * (size_t)m->w + (size_t)(x - m->x0),
           cov, (size_t)len);''', '''    uint8_t *dst = m->mask + (size_t)(y - m->y0) * (size_t)m->w + (size_t)(x - m->x0);
    if (cov) memcpy(dst, cov, (size_t)len);
    else memset(dst, 255, (size_t)len);''')

marker = 'static void\nsvg_render_root('
helper = '''static gboolean
svg_hard_edges(void)
{
    static int enabled = -1;
    if (enabled < 0) enabled = getenv("M35_SVG_AA") == NULL;
    return enabled;
}

'''
# Mask rendering has a separate graphics context.
edit(svg, '    gfx_t *mcr = gfx_create(rgb);',
     '''    gfx_t *mcr = gfx_create(rgb);
    if (svg_hard_edges()) gfx_set_antialias(mcr, GFX_ANTIALIAS_NONE);''')
decl = 'static gboolean svg_hard_edges(void);\n\n'
edit(svg, '#include "svg.h"', '#include "svg.h"\n#include <stdio.h>\n#include <stdlib.h>\n#include <time.h>\n\n' + decl)
edit(svg, marker, helper + marker)
edit(svg, '''    gfx_save(cr);
    gfx_rectangle(cr, 0, 0, width, height);''',
     '''    gfx_save(cr);
    if (svg_hard_edges()) gfx_set_antialias(cr, GFX_ANTIALIAS_NONE);
    gfx_rectangle(cr, 0, 0, width, height);''')
edit(svg, '    svg_render_root(cr, svg, width, height, styles, inherited, NULL);',
     '''    if (!getenv("M35_SVG_PROFILE")) {
        svg_render_root(cr, svg, width, height, styles, inherited, NULL);
        return;
    }
    struct timespec start, end;
    clock_gettime(CLOCK_MONOTONIC, &start);
    svg_render_root(cr, svg, width, height, styles, inherited, NULL);
    clock_gettime(CLOCK_MONOTONIC, &end);
    fprintf(stderr, "M35 SVG raster_us=%lld aa=%d size=%.0fx%.0f\\n",
            (long long)(end.tv_sec - start.tv_sec) * 1000000 +
            (end.tv_nsec - start.tv_nsec) / 1000, !svg_hard_edges(), width, height);''')

marker = 'static void\nfetch_surface('
helper = '''/* Pixel-center nearest samples, stepping in 32.32 across the row.
 * The common in-bounds span avoids wrap and texel format checks per pixel. */
static int
fetch_nearest_axis(const gfx_surface_t *s, const gfx_matrix_t *m,
                   gfx_extend_t ext, int x, int y, int len, uint32_t *out)
{
    if (m->xy || m->yx || m->xx <= 0 || m->yy <= 0 ||
        s->format != GFX_FORMAT_ARGB32 || len <= 0)
        return 0;
    double u = m->xx * (x + 0.5) + m->x0;
    double v = m->yy * (y + 0.5) + m->y0;
    double end = u + (len - 1) * m->xx;
    if (!(fabs(u) < 1e6 && fabs(end) < 1e6 && fabs(v) < 1e6 && m->xx < 1e6))
        return 0;
    int64_t pos = (int64_t)llround(u * 4294967296.0);
    int64_t step = (int64_t)llround(m->xx * 4294967296.0);
    int sy = wrap((int)floor(v), s->height, ext);
    if (sy < 0) {
        memset(out, 0, (size_t)len * sizeof *out);
        return 1;
    }
    const uint32_t *row = (const void *)(s->data + (size_t)sy * s->stride);
    if (pos >= 0 && ((pos + (len - 1) * step) >> 32) < s->width) {
        for (int i = 0; i < len; ++i, pos += step)
            out[i] = row[pos >> 32];
    } else {
        for (int i = 0; i < len; ++i, pos += step) {
            int sx = wrap((int)(pos >> 32), s->width, ext);
            out[i] = sx < 0 ? 0 : row[sx];
        }
    }
    return 1;
}

'''
edit(pattern, marker, helper + marker)
edit(pattern, '''    /* Texels per pixel along each pixel axis:''',
     '''    static int cheap = -1;
    if (cheap < 0) cheap = getenv("M35_FILTERED_IMAGES") == NULL;
    if ((nearest || (cheap && pat->filter == GFX_FILTER_GOOD)) &&
        fetch_nearest_axis(s, m, ext, x, y, len, out))
        return;
    /* Texels per pixel along each pixel axis:''')
