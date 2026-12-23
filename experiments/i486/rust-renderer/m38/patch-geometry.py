"""Keep selected fragments and image tiles in the reflowed zoom geometry."""
from pathlib import Path
import sys


def replace(source, before, after):
    if source.count(before) != 1:
        raise ValueError(f'Expected one occurrence of {before!r}')
    return source.replace(before, after)


engine_path, paint_path = map(Path, sys.argv[1:])
engine, paint = engine_path.read_text(), paint_path.read_text()
engine = replace(engine, '    const ns_node *hovered;',
                 '    const ns_node *hovered;\n    const ns_node *fragment_target;')
engine = replace(engine, 'int m32_resize(m13_doc *d, int w, int h, int zoom, int *scroll)',
                 '''static int m38_fragment_position(m13_doc *, const ns_node *);

int m32_resize(m13_doc *d, int w, int h, int zoom, int *scroll)''')
engine = replace(engine, '''    reading_anchor anchor = {0};
    if (d->zoom != zoom) anchor = reading_capture(d, *scroll);''',
                 '''    const ns_node *fragment = d->fragment_target;
    if (fragment && m38_fragment_position(d, fragment) != *scroll)
        fragment = NULL;
    reading_anchor anchor = {0};
    if (!fragment && d->zoom != zoom) anchor = reading_capture(d, *scroll);''')
engine = replace(engine, '''    *scroll = reading_restore(d, anchor, *scroll);''',
                 '''    int aligned = fragment ? m38_fragment_position(d, fragment) : -1;
    *scroll = aligned >= 0 ? aligned : reading_restore(d, anchor, *scroll);''')
engine = replace(engine, '''    if(!d||d!=active||!id)return -1;
    if(!*id)return 0;''',
                 '''    if(!d||d!=active||!id)return -1;
    d->fragment_target = NULL;
    if(!*id)return 0;''')
engine = replace(engine, '''    if(!target)return !g_ascii_strcasecmp(id,"top")?0:-1;
    double y=0;''',
                 '''    if(!target)return !g_ascii_strcasecmp(id,"top")?0:-1;
    int position = m38_fragment_position(d, target);
    if (position >= 0) d->fragment_target = target;
    return position;
}

static int m38_fragment_position(m13_doc *d, const ns_node *target)
{
    double y=0;''')

# An intrinsic CSS background has the same zoomed size as an intrinsic
# HTML image. Explicit sizes, cover, and contain still use their normal
# positioning-area calculations.
paint = replace(paint, '    double draw_w = iw, draw_h = ih;',
                '''    extern double m35_reading_scale(void);
    double zoom = m35_reading_scale();
    double draw_w = iw * zoom, draw_h = ih * zoom;''')
paint = replace(paint, '''        else if (wa && ha) { draw_w = iw; draw_h = ih; }
    }
    if (draw_w < 1) draw_w = 1;
    if (draw_h < 1) draw_h = 1;''',
                '''    }
    if (!(draw_w > 0 && draw_h > 0)) return;''')

# Expose the actual post-resize layout to the existing optional diagnostic.
start = engine.index('    const char *trace=getenv("M23_LAYOUT_TRACE");')
end = engine.index('    if(getenv("M21_LAYOUT_DIAG")){', start)
trace = engine[start:end]
engine = engine[:start] + engine[end:]
engine = replace(engine, '''    w07_release_layout_transients();w07_release_css_transients();
}''', trace + '''    w07_release_layout_transients();w07_release_css_transients();
}''')
engine_path.write_text(engine)
paint_path.write_text(paint)
