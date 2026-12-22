"""Accelerate exact 2:1 image reduction at whole or half pixel alignment."""
from pathlib import Path
import sys


path = Path(sys.argv[1])
source = path.read_text()
helper = """static void
fetch_half_size(const gfx_surface_t *s, gfx_extend_t ext,
                int left, int top, int len, uint32_t *out)
{
    int y0 = wrap(top, s->height, ext);
    int y1 = wrap(top + 1, s->height, ext);
    for (int i = 0; i < len; i++, left += 2) {
        int x0 = wrap(left, s->width, ext);
        int x1 = wrap(left + 1, s->width, ext);
        uint32_t a = (x0 >= 0 && y0 >= 0) ? texel(s, x0, y0) : 0;
        uint32_t b = (x1 >= 0 && y0 >= 0) ? texel(s, x1, y0) : 0;
        uint32_t c = (x0 >= 0 && y1 >= 0) ? texel(s, x0, y1) : 0;
        uint32_t d = (x1 >= 0 && y1 >= 0) ? texel(s, x1, y1) : 0;
        /* Independent 16-bit lanes retain the exact four-tap average. */
        const uint32_t lanes = 0x00ff00ffu, round = 0x00020002u;
        uint32_t rb = (a & lanes) + (b & lanes) + (c & lanes) + (d & lanes);
        uint32_t ag = ((a >> 8) & lanes) + ((b >> 8) & lanes) +
                      ((c >> 8) & lanes) + ((d >> 8) & lanes);
        out[i] = (((rb + round) >> 2) & lanes) |
                 ((((ag + round) >> 2) & lanes) << 8);
    }
}

"""
start = "static void\nfetch_surface(const gfx_source *src, int y, int x, int len, uint32_t *out)"
fallback = """    /* Shrinking: the average of nx x ny point samples spread over the
     * pixel's footprint. */"""
fast = """    if (nx == 2 && ny == 2 && du == 2 && m->yy == 2 &&
        m->xy == 0 && dv == 0 && s->format == GFX_FORMAT_ARGB32 &&
        fabs(u0) < 1e6 && fabs(v0) < 1e6 &&
        u0 * 2 == floor(u0 * 2) && v0 * 2 == floor(v0 * 2)) {
        fetch_half_size(s, ext, (int)floor(u0 - 0.5), (int)floor(v0 - 0.5), len, out);
        return;
    }
"""
if source.count(start) != 1 or source.count(fallback) != 1:
    raise SystemExit(f"{path}: could not locate the image resampler")
path.write_text(source.replace(start, helper + start).replace(fallback, fast + fallback))
