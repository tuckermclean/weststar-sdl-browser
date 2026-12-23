"""Send completed document bands and image damage to their X11 location."""
from pathlib import Path
import hashlib
import json
import sys


def edit(path, old, new):
    source = path.read_text()
    if source.count(old) != 1:
        raise SystemExit(f"{path}: expected one occurrence of {old!r}")
    path.write_text(source.replace(old, new))


shell, vendor, impl = map(Path, sys.argv[1:4])
connection = vendor / "src/x11/connection.rs"
pixels = vendor / "src/pixel.rs"
edit(pixels, "    fn store(&self, value: u32, out: &mut [u8]) {",
     "    pub(crate) fn store(&self, value: u32, out: &mut [u8]) {")
edit(connection, "    /// Fill a rectangle in the backing pixmap and live window.", """    /// Upload a frame at a window offset, clipping the frame to the window.
    pub fn present_at(&mut self, window: WindowId, frame: &Frame<'_>, x: i32, y: i32) -> Result<()> {
        let state = self.state(window)?;
        let (pixmap, gc) = (state.pixmap, state.gc);
        let bounds = Rect::from_size(u32::from(state.width), u32::from(state.height));
        let area = Rect::new(x, y, frame.bounds().width, frame.bounds().height).intersect(&bounds);
        if area.is_empty() {
            return Ok(());
        }
        let source = Rect::new(area.x - x, area.y - y, area.width, area.height);
        let stride = self.image_format.row_stride(area.width);
        let mut pixels = std::mem::take(&mut self.scratch);
        self.pixel_format.convert(frame, source, stride, &mut pixels);
        let result = self.upload(pixmap, gc, area, &pixels, stride)
            .and_then(|_| self.copy_to_window(window.0, area))
            .and_then(|_| self.client.flush());
        self.scratch = pixels;
        result
    }

    /// Present tightly packed opaque RGB at a window offset.
    pub fn present_rgb_at(&mut self, window: WindowId, rgb: &[u8], dest: Rect) -> Result<()> {
        self.stage_rgb_at(window, rgb, dest)?;
        self.publish_area(window, dest)
    }

    /// Upload into the backing pixmap. Callers must serialize the entire
    /// transaction with event polling, which can service exposes.
    pub fn stage_rgb_at(&mut self, window: WindowId, rgb: &[u8], dest: Rect) -> Result<()> {
        let input_stride = (dest.width as usize).checked_mul(3);
        let Some(input_stride) = input_stride.filter(|stride|
            stride.checked_mul(dest.height as usize) == Some(rgb.len())) else {
            return Err(Error::Protocol("invalid RGB frame size".into()));
        };
        let state = self.state(window)?;
        let (pixmap, gc) = (state.pixmap, state.gc);
        let area = dest.intersect(&Rect::from_size(u32::from(state.width), u32::from(state.height)));
        if area.is_empty() {
            return Ok(());
        }
        let bpp = self.pixel_format.bytes_per_pixel();
        let stride = self.image_format.row_stride(area.width);
        let x = (area.x - dest.x) as usize;
        let y = (area.y - dest.y) as usize;
        let mut pixels = std::mem::take(&mut self.scratch);
        pixels.clear();
        pixels.resize(stride * area.height as usize, 0);
        for (row, output) in pixels.chunks_exact_mut(stride).enumerate() {
            let start = (y + row) * input_stride + x * 3;
            let input = rgb[start..start + area.width as usize * 3].chunks_exact(3);
            if self.pixel_format == PixelFormat::XRGB8888 {
                for (out, pixel) in output.chunks_exact_mut(4).zip(input) {
                    out.copy_from_slice(&[pixel[2], pixel[1], pixel[0], 0]);
                }
            } else if self.pixel_format == PixelFormat::RGB565 {
                for (out, pixel) in output.chunks_exact_mut(2).zip(input) {
                    let value = (u16::from(pixel[0] & 0xf8) << 8) |
                                (u16::from(pixel[1] & 0xfc) << 3) | u16::from(pixel[2] >> 3);
                    out.copy_from_slice(&value.to_le_bytes());
                }
            } else {
                for (out, pixel) in output.chunks_exact_mut(bpp).zip(input) {
                    let xrgb = (u32::from(pixel[0]) << 16) | (u32::from(pixel[1]) << 8) | u32::from(pixel[2]);
                    self.pixel_format.store(self.pixel_format.pack(xrgb), out);
                }
            }
        }
        let result = self.upload(pixmap, gc, area, &pixels, stride);
        self.scratch = pixels;
        result
    }

    pub fn publish_area(&mut self, window: WindowId, area: Rect) -> Result<()> {
        let state = self.state(window)?;
        let bounds = Rect::from_size(u32::from(state.width), u32::from(state.height));
        self.copy_to_window(window.0, area.intersect(&bounds))?;
        self.client.flush()
    }

    pub fn backing_bytes(&self, area: Rect) -> usize {
        self.image_format.row_stride(area.width) * area.height as usize
    }

    /// Capture the committed pixmap in the server's native pixel format.
    pub fn capture_backing(&mut self, window: WindowId, area: Rect) -> Result<Vec<u8>> {
        let state = self.state(window)?;
        let bounds = Rect::from_size(u32::from(state.width), u32::from(state.height));
        if area.is_empty() || area.intersect(&bounds) != area {
            return Err(Error::Protocol("snapshot outside X11 backing pixmap".into()));
        }
        let pixmap = state.pixmap;
        let mut reply = self.client.round_trip(&req::get_image(
            pixmap, area.x as i16, area.y as i16, area.width as u16, area.height as u16))?;
        let (_, _, pixels) = req::parse_image(&reply)
            .ok_or_else(|| Error::Protocol("short GetImage reply".into()))?;
        let offset = pixels.as_ptr() as usize - reply.as_ptr() as usize;
        let len = self.backing_bytes(area);
        if len > pixels.len() { return Err(Error::Protocol("short snapshot pixels".into())); }
        reply.copy_within(offset..offset + len, 0);
        reply.truncate(len);
        Ok(reply)
    }

    pub fn present_backing(&mut self, window: WindowId, area: Rect, bytes: &[u8]) -> Result<()> {
        let state = self.state(window)?;
        let bounds = Rect::from_size(u32::from(state.width), u32::from(state.height));
        if area.intersect(&bounds) != area || bytes.len() != self.backing_bytes(area) {
            return Err(Error::Protocol("snapshot geometry has changed".into()));
        }
        let (pixmap, gc) = (state.pixmap, state.gc);
        self.upload(pixmap, gc, area, bytes, self.image_format.row_stride(area.width))?;
        self.publish_area(window, area)
    }

    /// Fill a rectangle in the backing pixmap and live window.""")
edit(connection, """    pub fn fill_rect(&mut self, window: WindowId, area: Rect, xrgb: u32) -> Result<()> {
        let state = self.state(window)?;""", """    pub fn fill_rect(&mut self, window: WindowId, area: Rect, xrgb: u32) -> Result<()> {
        self.stage_fill_rect(window, area, xrgb)?;
        self.publish_area(window, area)
    }

    pub fn stage_fill_rect(&mut self, window: WindowId, area: Rect, xrgb: u32) -> Result<()> {
        let state = self.state(window)?;""")
edit(connection, """        self.client.send(&req::change_foreground(gc, 0))?;
        self.copy_to_window(window.0, area)?;
        self.client.flush()""",
     """        self.client.send(&req::change_foreground(gc, 0))?;
        Ok(())""")
edit(connection, """    pub fn scroll(&mut self, window: WindowId, area: Rect, dx: i32, dy: i32) -> Result<()> {
        let st = self.state(window)?;""", """    pub fn scroll(&mut self, window: WindowId, area: Rect, dx: i32, dy: i32) -> Result<()> {
        self.stage_scroll(window, area, dx, dy)?;
        self.publish_area(window, area)
    }

    pub fn stage_scroll(&mut self, window: WindowId, area: Rect, dx: i32, dy: i32) -> Result<()> {
        let st = self.state(window)?;""")
edit(connection, """        self.copy_to_window(window.0, area)?;
        self.client.flush()
    }

    /// Read back""", """        Ok(())
    }

    /// Read back""")
edit(connection, "    /// The keyboard map in use.", """    /// Whether the X server has mapped this window.
    pub fn is_mapped(&self, window: WindowId) -> Result<bool> {
        Ok(self.state(window)?.mapped)
    }

    /// The keyboard map in use.""")
checksum = vendor / ".cargo-checksum.json"
data = json.loads(checksum.read_text())
for path in (connection, pixels):
    data["files"][path.relative_to(vendor).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
checksum.write_text(json.dumps(data, separators=(",", ":")) + "\n")

decl = "    fn m13_hit(doc:*mut c_void,scroll:i32,x:i32,y:i32,out:*mut c_char,cap:usize)->i32;"
edit(shell, decl, """    fn m29_can_preview(doc:*const c_void)->i32;
    fn m30_relayout_images(doc:*mut c_void)->i32;
    fn m29_paint(doc:*mut c_void,scroll:i32,previous:i32,rgb:*mut u8,len:usize,rows:*mut i32,band:unsafe extern "C" fn(*mut c_void,*const u8,usize,i32,i32)->i32,ctx:*mut c_void,damage:i32,keep:unsafe extern "C" fn(*mut c_void)->i32,pending:*mut u8)->i32;
""" + decl)
edit(shell, "    needs_repaint: bool,", "    needs_repaint: bool,\n    pending_rows: [u8; MAX_PAINT_ROWS],")
edit(shell, "rgb:Vec::new(),link});", "rgb:Vec::new(),link,pending_rows:[0; MAX_PAINT_ROWS]});")
edit(shell, """        let (prior,mut rgb)=match previous {
            Some(v) if v.w==w&&v.h==h&&v.rgb.len()==(w*h*3) as usize => (if reuse && !v.needs_repaint {v.scroll as i32}else{-1},v.rgb),
            _=>(-1,vec![if sink.is_some(){255u8}else{0u8};(w*h*3) as usize]),
        };""",
     """        let interactive = sink.as_ref().is_some_and(|(_, _, ticket)| ticket.is_some());
        let was_complete = previous.as_ref().is_some_and(|view| !view.needs_repaint);
        let (prior, mut rgb, mut pending_rows) = match previous {
            Some(v) if v.w == w && v.h == h && v.rgb.len() == (w * h * 3) as usize => {
                let prior = if reuse && (interactive || !v.needs_repaint) { v.scroll as i32 } else { -1 };
                (prior, v.rgb, v.pending_rows)
            }
            _ => (-1, vec![if sink.is_some() { 255 } else { 0 }; (w * h * 3) as usize],
                  [0; MAX_PAINT_ROWS]),
        };""")
edit(shell, "        Ok(View{needs_repaint:false,w,h,scroll,doc_height:dh as u32,rgb,link:None})",
     """        if !interactive { pending_rows.fill(0); }
        Ok(View{needs_repaint:false,w,h,scroll,doc_height:dh as u32,rgb,link:None,pending_rows})""")
edit(shell, "type BandSink<'a> = dyn FnMut(&[u8],u32,u32)->R<()>+'a;",
     "type BandSink<'a> = dyn FnMut(&[u8],u32,u32,u32)->R<()>+'a;")
edit(shell, "struct BandProgress<'a> {sink:&'a mut BandSink<'a>,width:u32,error:Option<String>}",
     "struct BandProgress<'a> {sink:&'a mut BandSink<'a>,width:u32,all:bool,error:Option<String>,ticket:Option<&'a X11Paint<'a>>}")
edit(shell, "    // A uniform fill is not the first document content.",
     """    if progress.ticket.is_some_and(|ticket| !ticket.current()) { return 0; }
    if progress.all {
        progress.error = (progress.sink)(bytes, progress.width, top as u32, rows as u32).err();
        return i32::from(progress.error.is_none() && progress.ticket.is_none_or(X11Paint::current));
    }
    // A uniform fill is not the first document content.""")
edit(shell, "    progress.error=(progress.sink)(bytes,progress.width,(top+rows) as u32).err();",
     "    progress.error=(progress.sink)(bytes,progress.width,0,(top+rows) as u32).err();")
edit(shell, "sink:Option<&'a mut BandSink<'a>>)->R<View>",
     "sink:Option<(&'a mut BandSink<'a>,bool,Option<&'a X11Paint<'a>>)>)->R<View>")
edit(shell, "let actual=if let Some(sink)=sink {\n            let mut progress=BandProgress{sink,width:w,error:None};",
     """let actual=if let Some((sink,all,ticket))=sink {
            let mut progress=BandProgress{sink,width:w,all,error:None,ticket};""")
edit(shell, """            let result=unsafe{m18_paint(self.doc,scroll as i32,prior,rgb.as_mut_ptr(),rgb.len(),&mut rows,band_ready,(&mut progress as *mut BandProgress<'_>).cast())};""",
     """            let ctx = (&mut progress as *mut BandProgress<'_>).cast();
            let result = if let Some(ticket) = ticket {
                if std::env::var_os("M15_PROFILE").is_some() {
                    eprintln!("M29 PAINT_BEGIN y={scroll} geometry={w}x{h}");
                }
                ticket.position(scroll, scroll_x, if was_complete { prior } else { -1 }, reuse &&
                                unsafe { m29_can_preview(self.doc) } != 0);
                unsafe { m29_paint(self.doc, scroll as i32, prior, rgb.as_mut_ptr(), rgb.len(),
                                   &mut rows, band_ready, ctx, 0, paint_current, pending_rows.as_mut_ptr()) }
            } else {
                unsafe { m18_paint(self.doc, scroll as i32, prior, rgb.as_mut_ptr(), rgb.len(),
                                   &mut rows, band_ready, ctx) }
            };""")
edit(shell, '        if actual<0||actual as u32!=scroll{return Err("paint failed".into());}',
     """        if actual == PAINT_INTERRUPTED {
            eprintln!("M29 PAINT_INTERRUPTED y={scroll}");
            return Ok(View{needs_repaint:true,w,h,scroll,doc_height:dh as u32,rgb,link:None,pending_rows});
        }
        if actual<0||actual as u32!=scroll{return Err("paint failed".into());}""")
edit(shell, "let mut sink=|rgb:&[u8],w:u32,rows:u32|->R<()> {",
     "let mut sink=|rgb:&[u8],w:u32,_top:u32,rows:u32|->R<()> {")
edit(shell, "page.render_with(vp.w,vp.h,0,None,None,Some(&mut sink))?",
     "page.render_with(vp.w,vp.h,0,None,None,Some((&mut sink,false,None)))?")

anchor = "struct ImageResponse {"
edit(shell, anchor, impl.with_name("x11-input.rs").read_text() + "\n" + impl.with_name("x11-browser.rs").read_text() + "\n" + impl.read_text() + "\n" + anchor)
source = shell.read_text()
start = source.index("fn refresh(")
end = source.index("use std::cell::{Cell, RefCell};", start)
shell.write_text(source[:start] + source[end:])

edit(shell, "    fn service(&mut self, app: &mut App) -> R<bool> {\n        let mut redraw = false;",
     "    fn service(&mut self, app: &mut App) -> R<i32> {\n        let mut damage = 0;")
edit(shell, """                let changed = unsafe {
                    m25_finish_image(
                        page.doc, ticket, response.as_ref().map_or(ptr::null(), |r| r),
                    ) != 0
                };
                if let Some(view) = &mut app.view {
                    if changed {
                        // Keep the allocated RGB viewport and repaint its pixels.
                        let scroll = view.scroll;
                        view.needs_repaint = true;
                        app.reflow(scroll)?;
                        redraw = true;
                    }
                }""", """                damage = unsafe {
                    m25_finish_image(
                        page.doc, ticket, response.as_ref().map_or(ptr::null(), |r| r),
                    )
                };""")
edit(shell, "return Ok(redraw);", "return Ok(damage);")
edit(shell, "        Ok(redraw)\n    }\n}", "        Ok(damage)\n    }\n}")
edit(shell, '    app.defer_fixed_images=std::env::var_os("M25_VISIBLE_IMAGES").is_some();',
     '''    app.defer_fixed_images = std::env::var_os("M18_DEFER_IMAGES").is_none() &&
        std::env::var_os("M25_EAGER_IMAGES").is_none();''')
edit(shell, "        if images.service(&mut app)? {\n            app.present(&mut conn,window)?;\n        }", """        let damage = images.service(&mut app)?;
        if damage != 0 {
            redraw_x11_image(&mut app, &mut conn, window, damage)?;
        }""")

edit(shell, "fn present(&self,conn:&mut protolith::x11::Connection,window:protolith::x11::WindowId)->R<()> {",
     "fn present(&self,conn:&X11Ui,window:protolith::x11::WindowId)->R<()> {")
edit(shell, "        conn.present(window,&frame).map_err(err)",
     "        conn.draw(|x| x.present(window,&frame).map_err(err))")
edit(shell, """    use protolith::x11::{Connection,WindowOptions};
    let mut conn=Connection::open().map_err(err)?;
    let window=conn.create_window(WindowOptions::new(app.w,app.h).title("Stele / Weststar M13").class("stele-weststar","SteleWeststar")).map_err(err)?;""",
     """    let (conn, (w, h)) = X11Ui::open(&app)?;
    let window = conn.shared.window;
    (app.w, app.h) = (w, h);""")
edit(shell, """    refresh(&mut app,&mut conn,window)?;
    loop {
        let damage = images.service(&mut app)?;
        if damage != 0 {
            redraw_x11_image(&mut app, &mut conn, window, damage)?;
        }
        let first=if images.pending.is_some() {
            match conn.wait_event_timeout(std::time::Duration::from_millis(25)).map_err(err)? {
                Some(event)=>event,
                None=>continue,
            }
        }else{
            conn.wait_event().map_err(err)?
        };
        let mut batch=vec![first];
        while let Some(ev)=conn.poll_event().map_err(err)? {batch.push(ev);}""",
     """    refresh(&mut app, &conn, window, true)?;
    loop {
        let first = match conn.event(Some(Duration::ZERO))? {
            Some(event) => event,
            None => {
                if let Some(view) = app.view.as_ref().filter(|view| view.needs_repaint) {
                    let y = view.scroll;
                    repaint_x11(&mut app, &conn, window, y, false)?;
                    continue;
                }
                let damage = images.service(&mut app)?;
                if damage != 0 {
                    redraw_x11_image(&mut app, &conn, window, damage)?;
                    continue;
                }
                let timeout = images.pending.is_some().then(|| Duration::from_millis(25));
                let Some(event) = conn.event(timeout)? else { continue; };
                event
            }
        };
        let mut batch=vec![first];
        while let Some(event)=conn.event(Some(Duration::ZERO))? {batch.push(event);}""")
edit(shell, '                    if let Err(e)=app.reflow(scroll){app.view=None;app.status=e;}',
     '                    repaint_x11(&mut app, &conn, window, scroll, true)?;\n                    continue;')
edit(shell, """                XIntent::ScrollBy(d)=>{
                    if let Some(v)=&app.view{
                        let y=(v.scroll as i64+d as i64).clamp(0,(v.doc_height-v.h) as i64) as u32;
                        if y!=v.scroll{if let Err(e)=app.reflow(y){app.status=e;}}
                    }
                },""", """                XIntent::ScrollBy(d) => {
                    if let Some(view) = &app.view {
                        let y = scroll_target(view.scroll, view.doc_height - view.h, d);
                        if y != view.scroll {
                            repaint_x11(&mut app, &conn, window, y, false)?;
                        }
                    }
                    continue;
                },""")
# Local anchors have the same live painter as wheel and keyboard scrolls.
source = shell.read_text()
start = source.index("fn run_x11(")
end = source.index("fn run()->R<()>", start)
loop = source[start:end].replace("app.same_document()", "same_document_x11(&mut app, &conn, window)")
loop = loop.replace("if reload{refresh(&mut app,&mut conn,window)?;}else{app.present(&mut conn,window)?;}",
                    "if reload { refresh(&mut app, &conn, window, false)?; } else { draw_x11_chrome(&app, &conn, window)?; }")
shell.write_text(source[:start] + loop + source[end:])

edit(shell, "                // Only the X11 thread touches C state. A reply from a",
     "                // Only the browser thread touches C state. A reply from a")

edit(shell, "                        unsafe { m25_finish_image(page.doc, ticket, ptr::null()) };",
     """                        let failed = unsafe { m25_finish_image(page.doc, ticket, ptr::null()) };
                        if failed == IMAGE_RELAYOUT || damage == 0 { damage = failed; }""")

# Extend the shared document session, keeping headless callers at 100% zoom.
edit(shell, "use stele::backend::x11::{self as xproto, XIntent, EditIntent};",
     "use stele::backend::x11::{XIntent, EditIntent};\nuse stele::fetch::{Fetch, http1::Http1Client};")
edit(shell, "    fn m25_open(html:", "    fn m32_open(html:")
edit(shell, "ctx:*mut c_void,defer_fixed_images:i32)->*mut c_void;",
     "ctx:*mut c_void,defer_fixed_images:i32,zoom:i32)->*mut c_void;")
edit(shell, "    fn m13_height(doc:*const c_void)->i32;", """    fn m13_height(doc:*const c_void)->i32;
    fn m33_cache_budget(doc: *mut c_void, bytes: usize, scroll: i32) -> usize;
    fn m32_width(doc: *const c_void) -> i32;
    fn m32_resize(doc: *mut c_void, w: i32, h: i32, zoom: i32) -> i32;
    fn m32_pan(doc: *mut c_void, x: i32) -> i32;
    fn m32_scroll_block(doc: *mut c_void, scroll: i32, x: i32, y: i32, dx: i32, dy: i32) -> i32;
    fn m32_block_bar(doc: *mut c_void, scroll: i32, x: i32, y: i32) -> i32;
    fn m32_control(doc: *mut c_void, scroll: i32, x: i32, y: i32) -> *const c_void;
    fn m32_control_kind(node: *const c_void) -> i32;
    fn m32_value(node: *const c_void) -> *const c_char;
    fn m32_edit(doc: *mut c_void, node: *mut c_void, value: *const c_char, caret: usize);
    fn m32_check(doc: *mut c_void, node: *mut c_void);
    fn m32_tab(doc: *mut c_void, node: *const c_void, reverse: i32) -> *const c_void;
    fn m32_submit(doc: *mut c_void, node: *const c_void,
        save: unsafe extern "C" fn(*mut c_void, i32, *const c_char, *const u8, usize),
        ctx: *mut c_void) -> i32;""")
edit(shell, "struct Resources {\n    base: Url,", """struct Resources {
    ui: Option<std::sync::Weak<X11Shared>>,
    http: Option<Http1Client>,
    saved_assets: Option<SharedAssets>,
    css_lookahead: CssLookahead,
    base: Url,""")
edit(shell, "        Self { base,trusted,css_bytes", "        Self { ui: None, http: None, saved_assets: None, css_lookahead: CssLookahead::default(), base,trusted,css_bytes")
edit(shell, "    fn get(&mut self, kind:u32, href:&str)", """    fn fetch(&mut self, url: Url, kind: u32) -> Result<Arc<fetch::Response>, fetch::FetchError> {
        if let Some(cache) = &self.saved_assets {
            if let Some(response) = cache.lock().unwrap().get(&url, kind) {
                if std::env::var_os("M15_PROFILE").is_some() {
                    eprintln!("M34 ASSET_REUSE kind={kind} bytes={}", response.body.len());
                }
                return Ok(response);
            }
        }
        if kind == 1 {
            if let Some(result) = self.css_lookahead.request(&url, self.http.as_mut(), self.saved_assets.as_ref()) {
                return result.map(|response| self.store_asset(url, kind, response));
            }
        }
        let request = Request::get(url);
        let response = if let Some(http) = self.http.as_mut().filter(|_|
            matches!(request.url.scheme().as_str(), "http" | "https"))
        {
            if kind == 1 {
                http.fetch_with_wire_limit(&request, Some(CSS_WIRE_LIMIT), |_, _| {})
            } else {
                http.fetch(&request)
            }
        } else {
            fetch::fetch(&request)
        }?;
        Ok(self.store_asset(request.url, kind, response))
    }

    fn store_asset(&mut self, url: Url, kind: u32, mut response: fetch::Response) -> Arc<fetch::Response> {
        let retain = response.status / 100 == 2 && retain_response(&response);
        response.headers.retain(|(name, _)| name.eq_ignore_ascii_case("content-type")
            || name.eq_ignore_ascii_case("content-encoding"));
        response.headers.shrink_to_fit();
        let response = Arc::new(response);
        if retain {
            if let Some(cache) = &self.saved_assets {
                cache.lock().unwrap().insert(url, kind, Arc::clone(&response));
            }
        }
        response
    }

    fn get(&mut self, kind:u32, href:&str)""")
edit(shell, "    let res=&mut *(ctx as *mut Resources);", """    let res=&mut *(ctx as *mut Resources);
    match kind {
        3 => {
            if res.css_lookahead.enabled { res.css_lookahead.add(Url::new(href)); }
            return 0;
        }
        4 => return i32::from(res.css_lookahead.enabled),
        5 => { res.css_lookahead.finish(); return 0; }
        _ => {}
    }""")
edit(shell, "        let r=fetch::fetch(&Request::get(url)).ok()?;", "        let r=self.fetch(url,kind).ok()?;")
edit(shell, "        let name=url.as_str().to_string();\n        let r=match fetch::fetch(&Request::get(url))",
     """        let name=url.as_str().to_string();
        if let Some(ui) = self.ui.as_ref().and_then(std::sync::Weak::upgrade) {
            ui.resource_status(format!("Loading stylesheet {}", asset_name(&url)));
        }
        let r=match self.fetch(url,1)""")
edit(shell, "        if r.status/100!=2{eprintln!(\"M19 CSS REJECT", """        if let Some(ui) = self.ui.as_ref().and_then(std::sync::Weak::upgrade) {
            ui.resource_status("Applying styles and laying out page".into());
        }
        if r.status/100!=2{eprintln!("M19 CSS REJECT""")
source = shell.read_text()
assert source.count("self.scratch=r.body;") == 2
source = source.replace("self.scratch=r.body;",
                        "self.scratch=Arc::try_unwrap(r).map_or_else(|r| r.body.clone(), |r| r.body);")
shell.write_text(source.replace('eprintln!("M13 CSS {} {}",r.final_url.as_str(),self.scratch.len());',
    'eprintln!("M13 CSS {} {}",self.final_css_url.as_ref().unwrap().to_string_lossy(),self.scratch.len());'))
edit(shell, "struct Session {\n    final_url: Url,", """struct Session {
    zoom: u32,
    opened_zoom: u32,
    scroll_x: u32,
    cache_limit: usize,
    allow_history: bool,
    final_url: Url,""")
edit(shell, "w:u32,h:u32,scroll:u32,doc_height:u32,rgb", "w:u32,h:u32,scroll:u32,doc_height:u32,scroll_x:u32,doc_width:u32,rgb")
edit(shell, """    fn load(url:&Url,trusted:bool)->R<Self>{
        if !allowed(url,trusted){return Err("network requires --trusted-network (experimental C engine)".into());}
        let r=fetch::fetch(&Request::get(Url::new(without_fragment(url.as_str())))).map_err(fetch::err_to_string)?;""",
     """    fn load(url:&Url,trusted:bool)->R<Self>{
        Self::load_request(Request::get(url.clone()), trusted, None, None)
    }

    fn load_request(mut request: Request, trusted: bool, mut http: Option<&mut Http1Client>,
                    ui: Option<std::sync::Weak<X11Shared>>) -> R<Self> {
        if !allowed(&request.url,trusted){return Err("network requires --trusted-network (experimental C engine)".into());}
        request.url = Url::new(without_fragment(request.url.as_str()));
        let result = if let Some(client) = http.as_deref_mut().filter(|_|
            matches!(request.url.scheme().as_str(), "http" | "https"))
        {
            client.fetch(&request)
        } else {
            fetch::fetch(&request)
        };
        let r = result.map_err(fetch::err_to_string)?;
        let allow_history = retain_response(&r);""")
edit(shell, '        eprintln!("M13 DOCUMENT {} bytes={}",r.final_url.as_str(),body.len());\n        let res=Resources::new(r.final_url.clone(),trusted);\n        Ok(Self{final_url:r.final_url,body,resources:Box::new(res),doc:ptr::null_mut(),dims:(0,0),defer_fixed_images:false})',
     '''        let log_url = r.final_url.as_str().split('?').next().unwrap_or("");
        eprintln!("M13 DOCUMENT {log_url} bytes={}",body.len());
        let mut res=Resources::new(r.final_url.clone(),trusted);
        res.ui = ui;
        res.http = http.as_deref().cloned();
        Ok(Self{zoom:100,opened_zoom:100,scroll_x:0,cache_limit:0,allow_history,final_url:r.final_url,body,
            resources:Box::new(res),doc:ptr::null_mut(),dims:(0,0),defer_fixed_images:false})''')
edit(shell, """        if w==0||w>800||h==0||h>600{return Err("viewport outside 1..800 x 1..600".into());}
        if self.doc.is_null()||self.dims!=(w,h){
            self.close();
            previous=None;""", """        if !viewport_fits(w,h.saturating_add(chrome::TOP_H + chrome::STATUS_H)) {
            return Err("Viewport exceeds the display buffer budget".into());
        }
        if self.doc.is_null()||self.dims!=(w,h)||self.zoom!=self.opened_zoom {
            previous=None;""")
edit(shell, """            self.doc=unsafe{m25_open(self.body.as_ptr(),self.body.len(),w as i32,h as i32,base.as_ptr(),resource,ctx,self.defer_fixed_images as i32)};""",
     """            if self.doc.is_null() {
                self.doc = unsafe { m32_open(self.body.as_ptr(), self.body.len(), w as i32, h as i32,
                    base.as_ptr(), resource, ctx, self.defer_fixed_images as i32, self.zoom as i32) };
            } else if unsafe { m32_resize(self.doc, w as i32, h as i32, self.zoom as i32) } == 0 {
                self.close();
                return Err("Could not lay out the resized page".into());
            }
            self.opened_zoom = self.zoom;""")
edit(shell, '        if dh<h as i32||dh>20000{return Err("invalid document height".into());}',
     '''        let dw = unsafe { m32_width(self.doc) };
        if dh < h as i32 || dw < w as i32 {return Err("invalid document size".into());}
        let scroll_x = unsafe { m32_pan(self.doc, self.scroll_x as i32) } as u32;
        let doc_width = dw as u32;
        self.scroll_x = scroll_x;
        if !self.doc.is_null() && sink.as_ref().is_some_and(|(_, _, ticket)| ticket.is_some()) {
            unsafe { m33_cache_budget(self.doc, self.cache_limit, scroll as i32); }
        }''')
# Three View constructions share the same dimensions and applied scroll.
edit_source = shell.read_text().replace("w,h,scroll,doc_height:dh as u32,rgb",
                                       "w,h,scroll,doc_height:dh as u32,scroll_x,doc_width,rgb")
shell.write_text(edit_source)
edit(shell, "let prior = if reuse && (interactive || !v.needs_repaint)", "let prior = if v.scroll_x == scroll_x && reuse && (interactive || !v.needs_repaint)")
edit(shell, "struct App {\n    defer_fixed_images:", """struct App {
    zoom: u32,
    scroll_x: u32,
    memory: RenderMemory,
    displayed_url: Option<Url>,
    history_move: Option<HistoryMove>,
    history_page: Option<HistoryPage>,
    http: Http1Client,
    request: Option<Request>,
    form: Option<FormEdit>,
    defer_fixed_images:""")
edit(shell, "Self{defer_fixed_images:false,history:", """Self{zoom:100,scroll_x:0,memory:RenderMemory::new(),displayed_url:None,history_move:None,history_page:None,http:Http1Client::new(),request:None,form:None,
            defer_fixed_images:false,history:""")
edit(shell, "    fn viewport(&self)->Rect{", """    fn page_status(&self) -> String {
        if self.loading {
            format!("Painting page | Zoom {}%", self.zoom)
        } else {
            format!("Ready | Zoom {}%", self.zoom)
        }
    }

    fn viewport(&self)->Rect{""")
edit(shell, '        if w>800||h>600||w==0||h<64{return Err("display exceeds 800x600 experiment".into());}',
     '        if !viewport_fits(w, h) {return Err("Display exceeds the viewport buffer budget".into());}')
edit(shell, "    pending: Option<(u64, std::thread::JoinHandle<Option<ImageResponse>>)>,",
     "    pending: Option<(u64, std::thread::JoinHandle<Option<ImageResponse>>, String)>,")
edit(shell, "is_some_and(|(_, worker)| worker.is_finished())", "is_some_and(|(_, worker, _)| worker.is_finished())")
edit(shell, "let (ticket, worker) = self.pending.take().unwrap();", "let (ticket, worker, _) = self.pending.take().unwrap();")
edit(shell, """                let trusted = page.resources.trusted;
                match std::thread""", """                let trusted = page.resources.trusted;
                let http = page.resources.http.clone();
                let saved_assets = page.resources.saved_assets.clone();
                let name = href.as_deref().map(|href| asset_name(&base.resolve(href))).unwrap_or_default();
                match std::thread""")
edit(shell, "                    let mut resources = Resources::new(base, trusted);",
     "                    let mut resources = Resources::new(base, trusted);\n                    resources.http = http;\n                    resources.saved_assets = saved_assets;")
edit(shell, "Ok(worker) => self.pending = Some((ticket, worker)),", "Ok(worker) => self.pending = Some((ticket, worker, name)),")
source = shell.read_text()
start = source.index("fn run_x11(")
end = source.index("fn run()->R<()>", start)
modules = ["x11-scrollbars.rs", "render-memory.rs", "history-resources.rs", "css-lookahead.rs", "x11-forms.rs", "x11-loop.rs"]
shell.write_text(source[:start] + "\n\n".join(impl.with_name(name).read_text() for name in modules)
                 + "\n\n" + source[end:])
# The former X11 fail path composed a full RGBA frame on top of render bands.
source = shell.read_text()
start = source.index("    fn present(&self,conn:&X11Ui")
end = source.index("    }\n}", start)
shell.write_text(source[:start] + source[end + len("    }\n"):])
