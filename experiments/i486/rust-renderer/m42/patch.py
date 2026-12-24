"""Use old and new paint bounds for color hover and native field focus."""
from pathlib import Path
import sys


def edit(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f'Expected one occurrence of {old!r}')
    return source.replace(old, new)


def engine(source):
    source = edit(source, '    GPtrArray *hover_compounds;', '''    GPtrArray *hover_compounds;
    GPtrArray *hover_color_selectors;
    gboolean hover_color_safe;''')
    source = edit(source, 'static void m37_prepare_hover(', '''static gboolean m42_collect_color_selectors(const ns_css_stylesheet *,
                                            ns_css_rule *, GPtrArray *);

static void m37_prepare_hover(''')
    source = edit(source, '    d->hover_local_background = TRUE;', '''    d->hover_local_background = TRUE;
    d->hover_color_safe = TRUE;
    if (!d->hover_color_selectors) d->hover_color_selectors = g_ptr_array_new();
    g_ptr_array_set_size(d->hover_color_selectors, 0);''')
    source = edit(source, '                d->hover_local_background = FALSE;',
                  '''                d->hover_local_background = FALSE;
            if (d->hover_color_safe && begin != d->hover_compounds->len &&
                !m42_collect_color_selectors(sheet, rule, d->hover_color_selectors))
                d->hover_color_safe = FALSE;''')
    source = edit(source, '    if(d->hover_compounds)g_ptr_array_free(d->hover_compounds, TRUE);',
                  '''    if(d->hover_compounds)g_ptr_array_free(d->hover_compounds, TRUE);
    if(d->hover_color_selectors)g_ptr_array_free(d->hover_color_selectors, TRUE);''')
    source = edit(source, 'int m37_hover(m13_doc *d,', Path(__file__).with_name(
        'interaction-bounds.inc').read_text() + '\nint m37_hover(m13_doc *d,')
    source = edit(source, '    gboolean local = m41_hover_bounds(d, scroll, old, target, &bounds);',
                  '''    gboolean local = m41_hover_bounds(d, scroll, old, target, &bounds);
    struct m42_targets targets = {0};
    gboolean bounded = !local && m42_hover_targets(d, old, target, &targets) &&
                       m42_reference_bounds(d, &targets, scroll, &bounds);''')
    source = edit(source, '        if (local && m41_hover_bounds(d, scroll, old, target, &bounds))',
                  '''        if ((local && m41_hover_bounds(d, scroll, old, target, &bounds)) ||
            (bounded && m42_reference_bounds(d, &targets, scroll, &bounds)))''')
    source = edit(source, 'clip ? box.bottom-box.top : d->height, clip != NULL);',
                  '''clip ? box.bottom-box.top : d->height,
                clip && (box.left != 0 || box.right != d->width));
    if (d->profile && clip && box.left == 0 && box.right == d->width)
        fprintf(stderr, "M42 BANDS top=%d bottom=%d\\n", box.top, box.bottom);''')
    return source


def shell(source):
    source = edit(source, '    fn m41_set_fast_paint(doc: *mut c_void, enabled: i32);',
                  '''    fn m41_set_fast_paint(doc: *mut c_void, enabled: i32);
    fn m42_focus(doc: *mut c_void, scroll: i32, node: *mut c_void, caret: usize);''')
    return edit(source, '''    unsafe { m32_edit(page.doc, node.cast_mut(), ptr::null(), caret); }
    repaint_x11(app, conn, window, scroll, true)''',
                '''    unsafe { m42_focus(page.doc, scroll as i32, node.cast_mut(), caret); }
    if repaint_x11_pixels(app, conn, window, 0)? {
        Ok(())
    } else {
        repaint_x11(app, conn, window, scroll, true)
    }''')


mode, path = sys.argv[1:]
path = Path(path)
path.write_text({'engine': engine, 'shell': shell}[mode](path.read_text()))
