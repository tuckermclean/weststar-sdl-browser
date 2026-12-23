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
        let result = self.upload(pixmap, gc, area, &pixels, stride)
            .and_then(|_| self.copy_to_window(window.0, area))
            .and_then(|_| self.client.flush());
        self.scratch = pixels;
        result
    }

    /// Fill a rectangle in the backing pixmap and live window.""")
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
                ticket.position(scroll, dh as u32 - h, reuse &&
                                unsafe { m29_can_preview(self.doc) } != 0)?;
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
edit(shell, anchor, impl.with_name("x11-input.rs").read_text() + "\n" + impl.read_text() + "\n" + anchor)
source = shell.read_text()
start = source.index("fn refresh(")
end = source.index("use std::cell::Cell;", start)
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
