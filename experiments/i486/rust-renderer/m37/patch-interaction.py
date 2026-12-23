"""Add viewport CSS and hover to the generated reading build."""
from pathlib import Path
import sys


def edit(source, before, after, count=1):
    if source.count(before) != count:
        raise ValueError(f'Expected {count} occurrences of {before!r}, found {source.count(before)}')
    return source.replace(before, after)


def engine_patch(engine, layout):
    # CSS 2.1 §10.3.5 resolves the auto inline margins of floats to zero.
    layout = edit(layout, '''block_apply_auto_inline_margins(ns_box *box, double available)
{
    const ns_style *st = box->style;''', '''block_apply_auto_inline_margins(ns_box *box, double available)
{
    const ns_style *st = box->style;
    if (float_side_of(st) >= 0) return;''')
    # A collapsible blank generated inline can still contribute its
    # horizontal padding. The spacer reserves width without adding line height.
    layout = edit(layout, '''    if (inline_atomic) {
        ns_box *inner = box_new(NS_BOX_BLOCK);
        inner->dom = host;
        inner->style = ps;
        collect_box_bg_image(inner, ps);
        if (txt && *txt) {''', '''    gboolean padded_blank = FALSE;
    if (!inline_atomic && ns_css_display_of(ps).outer == NS_DISPLAY_OUTER_INLINE &&
        text_is_ws_only(txt) && !style_has_atomic_inline_box(ps)) {
        const char *white_space = ns_style_keyword(ps, NS_CSS_WHITE_SPACE);
        if (!white_space || !strcmp(white_space, "normal") || !strcmp(white_space, "nowrap")) {
            double basis = ns_css_viewport_w();
            padded_blank =
                length_resolve_nonnegative(ns_style_get(ps, NS_CSS_PADDING_LEFT), basis, 0) > 0 ||
                length_resolve_nonnegative(ns_style_get(ps, NS_CSS_PADDING_RIGHT), basis, 0) > 0;
        }
    }
    if (inline_atomic || padded_blank) {
        ns_box *inner = box_new(padded_blank ? NS_BOX_TEXT : NS_BOX_BLOCK);
        inner->dom = host;
        inner->style = ps;
        if (!padded_blank) collect_box_bg_image(inner, ps);
        if (!padded_blank && txt && *txt) {''')
    layout = edit(layout, '''        box->content_height = asc + desc;
    } else {''', '''        box->content_height = asc + desc;
    } else if (box->kind == NS_BOX_TEXT && box->style && !box->text) {
        box->content_width =
            length_resolve_nonnegative(ns_style_get(box->style, NS_CSS_PADDING_LEFT),
                                       parent_content_width, 0) +
            length_resolve_nonnegative(ns_style_get(box->style, NS_CSS_PADDING_RIGHT),
                                       parent_content_width, 0);
        box->content_height = 0;
    } else {''')
    engine = edit(engine, '    GPtrArray *layout_sheets;', '''    GPtrArray *layout_sheets;
    GPtrArray *hover_compounds;
    const ns_node *hovered;
    gboolean interactive;''')
    engine = edit(engine, 'static void release_image_sheets(GPtrArray *sheets)',
                  Path(__file__).with_name('viewport-interaction.inc').read_text() +
                  '\nstatic void release_image_sheets(GPtrArray *sheets)')
    engine = edit(engine, 'int m30_relayout_images(m13_doc *d)\n{',
                  'static int m37_relayout(m13_doc *d, gboolean restyle)\n{')
    engine = edit(engine, '    if (d->layout_sheets) {\n        g_hash_table_destroy(d->styles);',
                  '    if (d->layout_sheets && (restyle || d->container_geometry)) {\n        g_hash_table_destroy(d->styles);')
    engine = edit(engine, '        if (!d->cache.pending_intrinsic) {\n            release_image_sheets',
                  '        if (!d->cache.pending_intrinsic && !m37_has_hover(d)) {\n            release_image_sheets')
    engine = edit(engine, 'static gboolean view_size_fits(', '''int m30_relayout_images(m13_doc *d)
{
    return m37_relayout(d, FALSE);
}

static gboolean view_size_fits(''')
    engine = edit(engine, 'void *ctx,int defer_fixed_images,int zoom){',
                  'void *ctx,int defer_fixed_images,int zoom,int interactive){')
    engine = edit(engine, '    d->base=g_strdup(base);',
                  '    d->base=g_strdup(base);\n    d->interactive = interactive;')
    engine = edit(engine, '''    m22_cascade_layout(d,sheets,d->layout_width);
    ns_css_relayout_leave();
    if (d->container_geometry && d->cache.pending_intrinsic)''',
                  '''    m22_cascade_layout(d,sheets,d->layout_width);
    ns_css_relayout_leave();
    m37_prepare_hover(d, sheets);
    if (m37_has_hover(d) || (d->container_geometry && d->cache.pending_intrinsic))''')
    engine = edit(engine, 'return m32_open(html,len,w,h,base,fetch,ctx,defer_fixed_images,100);',
                  'return m32_open(html,len,w,h,base,fetch,ctx,defer_fixed_images,100,FALSE);')
    engine = edit(engine, '''    ns_css_set_viewport(d->layout_width,d->layout_height);
    release_image_sheets(d->layout_sheets);
    d->layout_sheets = NULL;
    GPtrArray *sheets = g_ptr_array_new();
    collect(d,sheets,d->base);
    d->layout_sheets = sheets;
    if (!m30_relayout_images(d)) return 0;''',
                  '''    ns_css_set_viewport(d->layout_width,d->layout_height);
    if (d->hover_compounds) g_ptr_array_set_size(d->hover_compounds, 0);
    release_image_sheets(d->layout_sheets);
    GPtrArray *sheets = g_ptr_array_new();
    collect(d,sheets,d->base);
    d->layout_sheets = sheets;
    m37_prepare_hover(d, sheets);
    if (!m37_relayout(d, TRUE)) return 0;''')
    engine = edit(engine, '''    if(d->dom)ns_node_free(d->dom);
    release_image_sheets''', '''    ns_css_set_hover_node(NULL);
    if(d->hover_compounds)g_ptr_array_free(d->hover_compounds, TRUE);
    if(d->dom)ns_node_free(d->dom);
    release_image_sheets''')
    engine = edit(engine, 'static gboolean m32_nested_box(', '''int m37_hover(m13_doc *d, int scroll, int x, int y)
{
    if (!d || d != active || !d->root || !m37_has_hover(d)) return 0;
    const ns_node *target = NULL;
    if (x >= 0 && y >= 0 && x < d->width && y < d->height) {
        double px, py;
        m32_hit_point(d, scroll, x, y, &px, &py);
        target = ns_box_hit_dom(d->root, px, py);
    }
    if (target == d->hovered) return 0;
    const ns_node *old = d->hovered;
    d->hovered = target;
    ns_css_set_hover_node(target);
    if (!m37_hover_changed(d, old, target)) return 0;
    GHashTable *offsets = NULL;
    if (d->nested_scroll) {
        offsets = g_hash_table_new_full(g_direct_hash, g_direct_equal, NULL, g_free);
        m37_nested_offsets(d, d->root, offsets, FALSE);
    }
    int changed = m37_relayout(d, TRUE);
    if (offsets) {
        if (changed && g_hash_table_size(offsets))
            m37_nested_offsets(d, d->root, offsets, TRUE);
        g_hash_table_destroy(offsets);
    }
    if (changed) d->reset_view = TRUE;
    return changed;
}

static gboolean m32_nested_box(''')
    return engine, layout


def shell_patch(shell):
    shell = edit(shell, 'ctx:*mut c_void,defer_fixed_images:i32,zoom:i32)->*mut c_void;',
                 'ctx:*mut c_void,defer_fixed_images:i32,zoom:i32,interactive:i32)->*mut c_void;')
    shell = edit(shell, '    fn m32_width(doc: *const c_void) -> i32;',
                 '''    fn m32_width(doc: *const c_void) -> i32;
    fn m37_viewport_interaction(doc: *const c_void) -> u32;
    fn m37_hover(doc: *mut c_void, scroll: i32, x: i32, y: i32) -> i32;''')
    shell = edit(shell, 'doc_width:u32,rgb:Vec<u8>', 'doc_width:u32,interaction:u32,rgb:Vec<u8>')
    shell = edit(shell, '''                self.doc = unsafe { m32_open(self.body.as_ptr(), self.body.len(), w as i32, h as i32,
                    base.as_ptr(), resource, ctx, self.defer_fixed_images as i32, self.zoom as i32) };''',
                 '''                let interactive = sink.as_ref().is_some_and(|(_, _, ticket)| ticket.is_some());
                self.doc = unsafe { m32_open(self.body.as_ptr(), self.body.len(), w as i32, h as i32,
                    base.as_ptr(), resource, ctx, self.defer_fixed_images as i32, self.zoom as i32,
                    i32::from(interactive)) };''')
    shell = edit(shell, '        let doc_width = dw as u32;',
                 '''        let doc_width = dw as u32;
        let interaction = unsafe { m37_viewport_interaction(self.doc) };''')
    shell = edit(shell, 'w,h,scroll,doc_height:dh as u32,scroll_x,doc_width,rgb',
                 'w,h,scroll,doc_height:dh as u32,scroll_x,doc_width,interaction,rgb', count=3)

    shell = edit(shell, '    Pan { x: Option<u32>, y: Option<u32> },',
                 '    Pan { x: Option<u32>, y: Option<u32> },\n    Pointer(Option<(i32, i32)>),')
    shell = edit(shell, '    shown: Option<ShownView>,\n    closed: bool,',
                 '''    shown: Option<ShownView>,
    pointer: Option<(i32, i32)>,
    pointer_pending: bool,
    tracks_hover: bool,
    closed: bool,''')
    shell = edit(shell, '            shown: None, closed: false, error: None,',
                 '''            shown: None, pointer: None, pointer_pending: false, tracks_hover: false,
            closed: false, error: None,''')
    shell = edit(shell, '        let ready = |input: &mut X11Input| input.events.is_empty() && input.error.is_none();',
                 '''        let ready = |input: &mut X11Input| input.events.is_empty()
            && !input.pointer_pending && input.error.is_none();''')
    shell = edit(shell, '''        Ok(input.events.pop_front().map(|(event, epoch)| {
            self.observed_epoch.set(epoch);
            event
        }))''',
                 '''        if let Some((event, epoch)) = input.events.pop_front() {
            self.observed_epoch.set(epoch);
            return Ok(Some(event));
        }
        if std::mem::take(&mut input.pointer_pending) && input.tracks_hover {
            self.observed_epoch.set(self.shared.epoch.load(Ordering::Acquire));
            let pointer = input.pointer.filter(|&(x, y)| {
                ![input.bars.horizontal, input.bars.vertical].into_iter().flatten()
                    .any(|bar| x11_point_in_rect(bar.rect, x as i16, y as i16))
            });
            return Ok(Some(BrowserInput::Pointer(pointer)));
        }
        Ok(None)''')
    shell = edit(shell, '''        input.bars = bars;
        input.shown = Some(target.shown);''',
                 '''        input.bars = bars;
        input.tracks_hover = view.interaction & VIEW_HAS_HOVER != 0;
        if input.tracks_hover && input.shown != Some(target.shown) && input.pointer.is_some() {
            input.pointer_pending = true;
        }
        input.shown = Some(target.shown);''')
    shell = edit(shell, '''        if let Some(event) = event {
            let (action, redraw)''',
                 '''        if let Some(event) = event {
            let pointer = match event {
                Event::Motion { x, y, .. } | Event::PointerEntered { x, y, .. } => Some(Some((x, y))),
                Event::PointerLeft { .. } => Some(None),
                _ => None,
            };
            if let Some(pointer) = pointer {
                input.pointer = pointer;
                if input.tracks_hover {
                    input.pointer_pending = true;
                    shared.ready.notify_one();
                }
            }
            let (action, redraw)''')
    shell = edit(shell, 'const SCROLLBAR_SIZE: u32 = 11;',
                 '''const SCROLLBAR_SIZE: u32 = 11;
// Flags returned by the document's viewport interaction query.
const VIEW_SCROLL_X: u32 = 1;
const VIEW_SCROLL_Y: u32 = 2;
const VIEW_BAR_X: u32 = 4;
const VIEW_BAR_Y: u32 = 8;
const VIEW_HAS_HOVER: u32 = 16;''')
    shell = edit(shell, '''        let horizontal = max_x > 0 && vp.h > extent && vp.w > 2 * extent;
        let vertical = max_y > 0 && vp.w > extent && vp.h > 2 * extent;''',
                 '''        let horizontal = view.interaction & VIEW_BAR_X != 0 &&
            max_x > 0 && vp.h > extent && vp.w > 2 * extent;
        let vertical = view.interaction & VIEW_BAR_Y != 0 &&
            max_y > 0 && vp.w > extent && vp.h > 2 * extent;''')
    shell = edit(shell, '            BrowserInput::Page(XIntent::Click { x, y }) => {',
                 '''            BrowserInput::Pointer(pointer) => {
                let Some((page, view)) = app.session.as_ref().zip(app.view.as_ref()) else { continue; };
                let vp = app.viewport();
                let scroll = view.scroll;
                if conn.shared.input.lock().unwrap().chrome.navigating ||
                    conn.visible(vp) != Some((view.scroll_x, scroll)) {
                    continue;
                }
                let (x, y) = pointer.filter(|&(x, y)| x11_point_in_rect(vp, x as i16, y as i16))
                    .map_or((-1, -1), |(x, y)| (x - vp.x, y - vp.y));
                if unsafe { m37_hover(page.doc, scroll as i32, x, y) } != 0 {
                    repaint_x11(&mut app, &conn, window, scroll, false)?;
                }
            }
            BrowserInput::Page(XIntent::Click { x, y }) => {''')
    shell = edit(shell, '''    let x = x.unwrap_or(view.scroll_x).min(view.doc_width - view.w);
    let y = y.unwrap_or(view.scroll).min(view.doc_height - view.h);''',
                 '''    let x = x.filter(|_| view.interaction & VIEW_SCROLL_X != 0)
        .unwrap_or(view.scroll_x).min(view.doc_width - view.w);
    let y = y.filter(|_| view.interaction & VIEW_SCROLL_Y != 0)
        .unwrap_or(view.scroll).min(view.doc_height - view.h);''')
    return shell


mode, *paths = sys.argv[1:]
if mode == 'engine':
    engine_path, layout_path = map(Path, paths)
    engine, layout = engine_patch(engine_path.read_text(), layout_path.read_text())
    engine_path.write_text(engine)
    layout_path.write_text(layout)
elif mode == 'shell':
    path = Path(paths[0])
    path.write_text(shell_patch(path.read_text()))
else:
    raise ValueError(mode)
