"""Wire optional hard-edge paint and bounded document updates into the reading build."""
from pathlib import Path
import sys


here = Path(__file__).resolve().parent


def edit(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f'Expected one occurrence of {old!r}')
    return source.replace(old, new)


def engine(source):
    source = edit(source, 'struct m13_doc {', '''struct m41_span { uint16_t left, right, far_left, far_right; };
struct m41_rect { int left, top, right, bottom; };
struct m13_doc {
    gboolean hover_local_background;
    struct m41_rect hover_damage;''')
    source = edit(source, 'static void m37_prepare_hover(', '''extern void m41_materialize_rule(const ns_css_stylesheet *, ns_css_rule *);
static gboolean m41_local_background_rule(const ns_css_stylesheet *, ns_css_rule *);

static void m37_prepare_hover(''')
    source = edit(source, '    g_ptr_array_set_size(d->hover_compounds, 0);\n    for (guint i = 0; i < sheets->len; i++) {',
                  '''    g_ptr_array_set_size(d->hover_compounds, 0);
    d->hover_local_background = TRUE;
    for (guint i = 0; i < sheets->len; i++) {''')
    source = edit(source, '''            const ns_css_rule *rule = g_ptr_array_index(sheet->rules, j);
            m37_hover_selectors(d->hover_compounds, rule->selectors);''',
                  '''            ns_css_rule *rule = g_ptr_array_index(sheet->rules, j);
            guint begin = d->hover_compounds->len;
            m37_hover_selectors(d->hover_compounds, rule->selectors);
            if (d->hover_local_background && begin != d->hover_compounds->len &&
                !m41_local_background_rule(sheet, rule))
                d->hover_local_background = FALSE;''')
    source = edit(source, 'int m37_hover(m13_doc *d,', (here / 'damage.inc').read_text() + '\nint m37_hover(m13_doc *d,')
    source = edit(source, '    GHashTable *offsets = NULL;\n    if (d->nested_scroll) {',
                  '''    d->hover_damage = (struct m41_rect){0};
    struct m41_rect bounds = {0};
    gboolean local = m41_hover_bounds(d, scroll, old, target, &bounds);
    GHashTable *offsets = NULL;
    if (d->nested_scroll) {''')
    source = edit(source, '    if (changed) d->reset_view = TRUE;\n    return changed;',
                  '''    if (changed) {
        d->reset_view = TRUE;
        if (local && m41_hover_bounds(d, scroll, old, target, &bounds))
            d->hover_damage = bounds;
    }
    return changed;''')
    source = edit(source, 'void *ctx,int image_damage,m29_keep_fn keep,uint8_t *pending){',
                  '''void *ctx,int image_damage,m29_keep_fn keep,uint8_t *pending,
                 struct m41_span *pixels,const struct m41_rect *clip){''')
    source = edit(source, '    const size_t stride = (size_t)d->width * 3;\n    uint8_t restored_rows',
                  '''    const size_t stride = (size_t)d->width * 3;
    int left = clip ? clip->left : 0;
    int right = clip ? clip->right : d->width;
    uint8_t restored_rows''')
    source = edit(source, '''        if (image_damage < 0) {
            mark_rows(dirty, h, 0, h, 0);''',
                  '''        if (image_damage < 0) {
            mark_rows(dirty, h, clip ? clip->top : 0, clip ? clip->bottom : h, 0);''')
    source = edit(source, 'gfx_surface_t *s=gfx_image_surface_create(GFX_FORMAT_ARGB32,d->width,rows);',
                  'gfx_surface_t *s=gfx_image_surface_create(GFX_FORMAT_ARGB32,right-left,rows);')
    source = edit(source, 'gfx_surface_set_device_offset(s,0,-top);', 'gfx_surface_set_device_offset(s,-left,-top);')
    source = edit(source, 'const gboolean short_first_band = band && previous < 0',
                  'const gboolean short_first_band = (band || pixels) && previous < 0')
    source = edit(source, '''        for(int y=0;y<rows;y++)for(int x=0;x<d->width;x++){
            uint32_t v;memcpy(&v,p+(size_t)y*stride+4*x,4);
            size_t i=((size_t)(top+y)*d->width+x)*3;
            rgb[i]=v>>16;rgb[i+1]=v>>8;rgb[i+2]=v;
        }''', '''        for(int y=0;y<rows;y++) {
            uint8_t *out = rgb + ((size_t)(top+y)*d->width+left)*3;
            const uint8_t *in = p + (size_t)y*stride;
            if (!pixels) {
                for (int x=left; x<right; x++, in+=4, out+=3) {
                    uint32_t v;
                    memcpy(&v, in, 4);
                    out[0]=v>>16; out[1]=v>>8; out[2]=v;
                }
                continue;
            }
            struct m41_span span = {0};
            int gap = 4, gap_left = 0, gap_right = 0;
            for (int x=left; x<right; x++, in+=4, out+=3) {
                uint32_t v;
                memcpy(&v, in, 4);
                uint8_t r=v>>16, g=v>>8, b=v;
                if (out[0]==r && out[1]==g && out[2]==b) continue;
                if (!span.right) {
                    span.left = x;
                } else if (x - span.right > gap) {
                    gap = x - span.right;
                    gap_left = span.right;
                    gap_right = x;
                }
                span.right = x+1;
                out[0]=r; out[1]=g; out[2]=b;
            }
            if (gap_right) {
                span.far_left = gap_right;
                span.far_right = span.right;
                span.right = gap_left;
            }
            pixels[top+y] = span;
        }''')
    source = edit(source, 'band,ctx,0,NULL,NULL);', 'band,ctx,0,NULL,NULL,NULL,NULL);')
    source = edit(source, 'band,ctx,damage,keep,pending);', 'band,ctx,damage,keep,pending,NULL,NULL);')
    source = edit(source, 'int m13_paint(m13_doc *d,int scroll,', '''extern void m41_gfx_fast_edges(int);

void m41_set_fast_paint(m13_doc *d, int enabled)
{
    m41_gfx_fast_edges(enabled);
    if (d && d == active) {
        clear_scroll_cache(d);
        d->reset_view = TRUE;
    }
}

int m41_paint_pixels(m13_doc *d,int scroll,uint8_t *rgb,size_t len,int image_damage,
                     m29_keep_fn keep,void *ctx,uint8_t *pending,struct m41_span *pixels)
{
    if (!d || d != active) return -1;
    struct m41_rect box = d->hover_damage;
    d->hover_damage = (struct m41_rect){0};
    const struct m41_rect *clip = (!image_damage && box.right > box.left) ? &box : NULL;
    if (d->profile)
        fprintf(stderr, "M41 RASTER width=%d height=%d local=%d\\n",
                clip ? box.right-box.left : d->width,
                clip ? box.bottom-box.top : d->height, clip != NULL);
    return paint(d,scroll,scroll,rgb,len,NULL,NULL,ctx,image_damage,keep,pending,pixels,clip);
}

int m13_paint(m13_doc *d,int scroll,''')
    # Only the immediate same-position pixel repaint consumes local hover bounds.
    source = edit(source, '    return paint(d,scroll,previous,rgb,len,paint_rows,band,ctx,damage,keep,pending,NULL,NULL);',
                  '''    if (d && d == active) d->hover_damage = (struct m41_rect){0};
    return paint(d,scroll,previous,rgb,len,paint_rows,band,ctx,damage,keep,pending,NULL,NULL);''')
    return source


def gfx(source):
    source = edit(source, 'static gstate *\ngstate_new(', '''static __thread int m41_fast_edges;

void m41_gfx_fast_edges(int enabled)
{
    m41_fast_edges = enabled;
}

static gstate *
gstate_new(''')
    return edit(source, '    gs->aa = GFX_ANTIALIAS_DEFAULT;',
                '    gs->aa = m41_fast_edges ? GFX_ANTIALIAS_NONE : GFX_ANTIALIAS_DEFAULT;')


def css(source):
    return edit(source, '/* Absolutizes URLs in decls, custom props, pending decls and font faces;', '''void
m41_materialize_rule(const ns_css_stylesheet *sheet, ns_css_rule *rule)
{
    css_rule_parse_lazy_decls(sheet, rule);
}

/* Absolutizes URLs in decls, custom props, pending decls and font faces;''')


def shell(source):
    source = edit(source, '    fn m37_hover(doc: *mut c_void, scroll: i32, x: i32, y: i32) -> i32;',
                  '''    fn m37_hover(doc: *mut c_void, scroll: i32, x: i32, y: i32) -> i32;
    fn m41_set_fast_paint(doc: *mut c_void, enabled: i32);
    fn m41_paint_pixels(doc: *mut c_void, scroll: i32, rgb: *mut u8, len: usize,
        damage: i32, keep: unsafe extern "C" fn(*mut c_void) -> i32, ctx: *mut c_void,
        pending: *mut u8, pixels: *mut PixelSpan) -> i32;''')
    source = edit(source, 'struct App {', 'struct App {\n    fast_paint: bool,')
    source = edit(source, 'Self{zoom:100,scroll_x:0,memory:', 'Self{fast_paint:false,zoom:100,scroll_x:0,memory:')
    source = edit(source, 'enum BrowserInput {', 'enum BrowserInput {\n    TogglePaint,')
    source = edit(source, 'struct BrowserChrome {', 'struct BrowserChrome {\n    fast_paint: bool,')
    source = edit(source, '            width, height, url: app.history.current().as_str().into(),',
                  '            fast_paint: app.fast_paint, width, height, url: app.history.current().as_str().into(),')
    source = edit(source, '        input.chrome.status.clone_from(&app.status);',
                  '''        input.chrome.status.clone_from(&app.status);
        input.chrome.fast_paint = app.fast_paint;''')
    source = edit(source, '        chrome::draw(&mut surface, &packed, &state);',
                  '''        chrome::draw(&mut surface, &packed, &state);
        let button = packed.attest;
        if button.w >= 16 {
            let fill = if self.fast_paint { Color::rgb(252, 221, 150) } else { Color::rgb(207, 222, 240) };
            surface.fill_rect(button, fill);
            surface.draw_text(&TextRun {
                text: "AA", x: button.x + 3, baseline: button.y + 14, size_px: 12.0,
                color: Color::rgb(35, 51, 74),
                weight: stele::style::computed::FontWeight::Normal,
            });
        }''')
    source = edit(source, '''                    self.notice = Some("Weststar renderer");
                    return (None, true);''',
                  '''                    return ((!self.navigating).then_some(BrowserInput::TogglePaint), true);''')
    source = edit(source, '''            BrowserInput::Zoom(step) => {''',
                  '''            BrowserInput::TogglePaint => {
                app.fast_paint = !app.fast_paint;
                app.memory.back = None;
                let doc = app.session.as_ref().map_or(ptr::null_mut(), |page| page.doc);
                unsafe { m41_set_fast_paint(doc, i32::from(app.fast_paint)); }
                let scroll = app.view.as_ref().map_or(0, |view| view.scroll);
                app.status = if app.fast_paint { "Painting with hard edges" } else { "Painting with smooth edges" }.into();
                draw_x11_chrome(&app, &conn, window)?;
                repaint_x11(&mut app, &conn, window, scroll, true)?;
            }
            BrowserInput::Zoom(step) => {''')
    source = edit(source, '''            format!("Ready | Zoom {}%", self.zoom)''',
                  '''            let edges = if self.fast_paint { "Hard edges" } else { "Smooth edges" };
            format!("Ready | Zoom {}% | {edges}", self.zoom)''')
    source = edit(source, '''                if unsafe { m37_hover(page.doc, scroll as i32, x, y) } != 0 {''',
                  '''                if unsafe { m37_hover(page.doc, scroll as i32, x, y) } != 0
                    && !repaint_x11_pixels(&mut app, &conn, window, 0)?
                {''')
    source = edit(source, 'fn redraw_x11_image(app: &mut App,',
                  (here / 'pixel-damage.rs').read_text() + '\nfn redraw_x11_image(app: &mut App,')
    source = edit(source, '''fn redraw_x11_image(app: &mut App, conn: &X11Ui, window: WindowId, damage: i32) -> R<()> {
    let vp = app.viewport();''',
                  '''fn redraw_x11_image(app: &mut App, conn: &X11Ui, window: WindowId, damage: i32) -> R<()> {
    if damage != IMAGE_RELAYOUT && std::env::var_os("M28_FULL_IMAGE_REDRAW").is_none()
        && repaint_x11_pixels(app, conn, window, damage)?
    {
        return Ok(());
    }
    let vp = app.viewport();''')
    return source


mode, file = sys.argv[1:]
path = Path(file)
path.write_text(globals()[mode](path.read_text()))
