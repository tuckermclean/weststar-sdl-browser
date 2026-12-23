"""Use reflow's document anchor for the scroll position after text zoom."""
from pathlib import Path
import sys

path = Path(sys.argv[1])
source = path.read_text()
for old, new in [
    ('fn m32_resize(doc: *mut c_void, w: i32, h: i32, zoom: i32) -> i32;',
     'fn m32_resize(doc: *mut c_void, w: i32, h: i32, zoom: i32, scroll: &mut i32) -> i32;'),
    ("fn render_with<'a>(&mut self,w:u32,h:u32,scroll:u32,hit:",
     "fn render_with<'a>(&mut self,w:u32,h:u32,mut scroll:u32,hit:"),
    ('''            } else if unsafe { m32_resize(self.doc, w as i32, h as i32, self.zoom as i32) } == 0 {
                self.close();
                return Err("Could not lay out the resized page".into());
            }''',
     '''            } else {
                let mut anchored = scroll as i32;
                if unsafe { m32_resize(self.doc, w as i32, h as i32, self.zoom as i32, &mut anchored) } == 0 {
                    self.close();
                    return Err("Could not lay out the resized page".into());
                }
                scroll = anchored as u32;
            }'''),
    ('''                let y = app.view.as_ref().map_or(0, |view| view.scroll * zoom / app.zoom);
                app.scroll_x = app.scroll_x * zoom / app.zoom;''',
     '''                let y = app.view.as_ref().map_or(0, |view| view.scroll);'''),
    ('page.origin(app.zoom)', '(page.x, page.y)'),
    ('''    fn origin(&self, zoom: u32) -> (u32, u32) {
        (self.x.saturating_mul(zoom) / self.zoom, self.y.saturating_mul(zoom) / self.zoom)
    }
''', ''),
    ('''    zoom: u32,
    page: Session,''', '    page: Session,'),
    ('y, zoom: app.zoom, page', 'y, page'),
]:
    if source.count(old) != 1:
        raise ValueError(f'{path}: expected one occurrence of {old!r}')
    source = source.replace(old, new)
path.write_text(source)
