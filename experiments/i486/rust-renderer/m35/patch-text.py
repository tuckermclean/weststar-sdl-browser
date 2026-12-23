"""Draw normal and decorated device-pixel text through bitmap spans."""
from pathlib import Path
import sys

text, gfx = map(Path, sys.argv[1:])


def edit(path, old, new):
    source = path.read_text()
    if source.count(old) != 1:
        raise ValueError(f'{path}: expected one occurrence of {old!r}')
    path.write_text(source.replace(old, new))


edit(text, '    *p=(NsPangoRectangle){align_x(l,v)+x,v->top,w,v->asc+v->desc};',
     '''    *p=(NsPangoRectangle){align_x(l,v)+x,v->top,w,v->asc+v->desc};
    if (index >= v->pub.start_index && index < end) {
        Run run = run_at(l, index);
        if (run.shape) {
            p->y += v->asc + run.rect.y;
            p->height = run.rect.height;
        }
    }''')
edit(text, 'if(r->font.family==FAMILY_MONO || r->under || r->over || r->strike)return 0;',
     'if(r->font.family==FAMILY_MONO)return 0;')
marker = 'static void line_path(gfx_t *g,Line *v,double x,double y,int fill,int optimize,M17Stats *stats){'
edit(text, marker, Path(__file__).with_name('bitmap-text.inc').read_text() + '\n' + marker + '''
    int pixel_text = fill && optimize && m35_text_pixels(g);
    TextStripe stripes[3] = {0};''')
edit(text, '''            int fast=fill&&optimize?m17_proportional(g,&r,c,gx,gy):0;''',
     '''            int fast = pixel_text ? m17_proportional(g, &r, c, gx, gy) : 0;
            if (pixel_text && !fast) fast = m35_fixed_glyph(g, &r, c, gx, gy);''')
start = '            if(r.under)gfx_rectangle(g,gx,gy+font_ascent(&r.font)/(double)U+r.font.em*0.0625/U,w/(double)U,1);'
finish = '            if(fill){if(!fast)gfx_fill(g);if(r.fg)gfx_restore(g);}'
source = text.read_text()
a, b = source.index(start), source.index(finish) + len(finish)
text.write_text(source[:a] + '''            if (!pixel_text && r.under) gfx_rectangle(g, gx, gy + font_ascent(&r.font)/(double)U + r.font.em*0.0625/U, w/(double)U, 1);
            if (!pixel_text && r.over) gfx_rectangle(g, gx, gy, w/(double)U, 1);
            if (!pixel_text && r.strike) gfx_rectangle(g, gx, gy + font_ascent(&r.font)/(double)U - r.font.em*0.30/U, w/(double)U, 1);
            if (fill) { if (!fast) gfx_fill(g); if (r.fg) gfx_restore(g); }
        }
        if (pixel_text) {
            double baseline = gy + font_ascent(&r.font)/(double)U;
            double right = gx + w/(double)U;
            stripe_extend(g, &stripes[0], &r, !r.shape && r.under, gx, right,
                          baseline + r.font.em*0.0625/U);
            stripe_extend(g, &stripes[1], &r, !r.shape && r.over, gx, right, gy);
            stripe_extend(g, &stripes[2], &r, !r.shape && r.strike, gx, right,
                          baseline - r.font.em*0.30/U);''' + source[b:])
edit(text, '''        offset+=w;
    }
}
static void draw''', '''        offset+=w;
    }
    if (pixel_text)
        for (unsigned i = 0; i < 3; ++i) stripe_draw(g, &stripes[i]);
}
static void draw''')
with gfx.open('a') as out:
    out.write("""
int m35_text_pixels(gfx_t *g)
{
    int tx, ty;
    return m17_translation(g, &tx, &ty);
}

void m35_text_span(gfx_t *g, int x0, int x1, int y)
{
    int tx, ty;
    if (m17_translation(g, &tx, &ty))
        draw_pixel_rect(g, x0 + tx, y + ty, x1 + tx, y + ty + 1);
}
""")
