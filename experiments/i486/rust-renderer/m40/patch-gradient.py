"""Reuse the sampled source row while drawing a horizontal gradient box."""
from pathlib import Path
import sys


path = Path(sys.argv[1])
source = path.read_text()


def replace(old, new):
    global source
    if source.count(old) != 1:
        raise ValueError(f'Expected one occurrence of {old!r}')
    source = source.replace(old, new)


replace('    uint32_t      *srcbuf, *maskbuf;',
        '    int            source_row_ready;\n    uint32_t      *srcbuf, *maskbuf;')
replace('''        gfx_source_fetch(&d->src, y, x, len, d->srcbuf);
        gfx_composite_row(d->op, d->t->format, dst, d->srcbuf, total, len);''',
        '''        if (!d->source_row_ready)
            gfx_source_fetch(&d->src, y, x, len, d->srcbuf);
        gfx_composite_row(d->op, d->t->format, dst, d->srcbuf, total, len);''')
replace('''    gfx_source_fetch(&d->src, y, x, len, d->srcbuf);
    /* Unbounded:''', '''    if (!d->source_row_ready)
        gfx_source_fetch(&d->src, y, x, len, d->srcbuf);
    /* Unbounded:''')

marker = '/* Paints the clip box, or for a bounded operator the part of it a'
replace(marker, Path(__file__).with_name('gradient-rows.inc').read_text() + '\n' + marker)
replace('''    for (int y = y0; y < y1 && x1 > x0; y++)
        draw_span(d, y, x0, x1 - x0, NULL);''',
        '''    draw_rows(d, x0, y0, x1, y1);''')
replace('''    if (drawer_init(&d, g, x1 - x0)) {
        for (int y = y0; y < y1; y++)
            draw_span(&d, y, x0, x1 - x0, NULL);
    }
    drawer_free(&d);''', '''    if (drawer_init(&d, g, x1 - x0))
        draw_rows(&d, x0, y0, x1, y1);
    drawer_free(&d);''')
path.write_text(source)
