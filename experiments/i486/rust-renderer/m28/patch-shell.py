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
checksum = vendor / ".cargo-checksum.json"
data = json.loads(checksum.read_text())
for path in (connection, pixels):
    data["files"][path.relative_to(vendor).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
checksum.write_text(json.dumps(data, separators=(",", ":")) + "\n")

decl = "    fn m13_hit(doc:*mut c_void,scroll:i32,x:i32,y:i32,out:*mut c_char,cap:usize)->i32;"
edit(shell, decl, """    fn m28_scroll_delta(doc:*const c_void,scroll:i32,previous:i32)->i32;
    fn m28_repaint_image(doc:*mut c_void,scroll:i32,rgb:*mut u8,len:usize,damage:i32,rows:*mut i32,band:unsafe extern "C" fn(*mut c_void,*const u8,usize,i32,i32)->i32,ctx:*mut c_void)->i32;
""" + decl)
edit(shell, "type BandSink<'a> = dyn FnMut(&[u8],u32,u32)->R<()>+'a;",
     "type BandSink<'a> = dyn FnMut(&[u8],u32,u32,u32)->R<()>+'a;")
edit(shell, "struct BandProgress<'a> {sink:&'a mut BandSink<'a>,width:u32,error:Option<String>}",
     "struct BandProgress<'a> {sink:&'a mut BandSink<'a>,width:u32,all:bool,error:Option<String>}")
edit(shell, "    // A uniform fill is not the first document content.",
     """    if progress.all {
        progress.error = (progress.sink)(bytes, progress.width, top as u32, rows as u32).err();
        return i32::from(progress.error.is_none());
    }
    // A uniform fill is not the first document content.""")
edit(shell, "    progress.error=(progress.sink)(bytes,progress.width,(top+rows) as u32).err();",
     "    progress.error=(progress.sink)(bytes,progress.width,0,(top+rows) as u32).err();")
edit(shell, "sink:Option<&'a mut BandSink<'a>>)->R<View>",
     "sink:Option<(&'a mut BandSink<'a>,bool)>)->R<View>")
edit(shell, "let actual=if let Some(sink)=sink {\n            let mut progress=BandProgress{sink,width:w,error:None};",
     "let actual=if let Some((sink,all))=sink {\n            let mut progress=BandProgress{sink,width:w,all,error:None};")
edit(shell, "let mut sink=|rgb:&[u8],w:u32,rows:u32|->R<()> {",
     "let mut sink=|rgb:&[u8],w:u32,_top:u32,rows:u32|->R<()> {")
edit(shell, "page.render_with(vp.w,vp.h,0,None,None,Some(&mut sink))?",
     "page.render_with(vp.w,vp.h,0,None,None,Some((&mut sink,false)))?")

anchor = "struct ImageResponse {"
edit(shell, anchor, impl.read_text() + "\n" + anchor)
edit(shell, """    let surface = app.compose_rgb(app.history.current().as_str(), None);
    let chrome_frame = protolith::Frame::rgba8(surface.bytes(), w, h).map_err(err)?;
    if !had_document {
        conn.fill_rect(window, protolith::Rect::new(0, 0, w, h), 0xffffff).map_err(err)?;
    }
    for area in [layout.top, layout.status] {
        conn.present_rect(window, &chrome_frame,
            protolith::Rect::new(area.x, area.y, area.w, area.h)).map_err(err)?;
    }
    drop(surface);""", """    if !had_document {
        conn.fill_rect(window, protolith::Rect::new(0, 0, w, h), 0xffffff).map_err(err)?;
        present_startup(conn, window, layout.viewport, "Opening document")?;
    }
    present_x11_chrome(app, conn, window, app.history.current().as_str())?;""")
edit(shell, "    let mut publish=|surface:&MemSurface, first_rows:Option<u32>|->R<()> {", """    if fragment(app.history.current().as_str()).is_none() &&
        (app.defer_fixed_images || std::env::var_os("M18_DEFER_IMAGES").is_none()) &&
        std::env::var_os("M28_LEGACY_PRESENT").is_none() {
        if let Err(error) = load_x11_bands(app, conn, window) {
            app.status = format!("Failed: {error}");
            eprintln!("{}", app.status);
            app.loading = false;
            app.present(conn, window)?;
            if app.view.is_none() {
                present_startup(conn, window, layout.viewport, "Could not open the document")?;
            }
        }
        return Ok(());
    }
    let mut publish=|surface:&MemSurface, first_rows:Option<u32>|->R<()> {""")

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

edit(shell, """                XIntent::ScrollBy(d)=>{
                    if let Some(v)=&app.view{
                        let y=(v.scroll as i64+d as i64).clamp(0,(v.doc_height-v.h) as i64) as u32;
                        if y!=v.scroll{if let Err(e)=app.reflow(y){app.status=e;}}
                    }
                },""", """                XIntent::ScrollBy(d) => {
                    if let Err(error) = scroll_x11(&mut app, &mut conn, window, d) {
                        app.status = error;
                        app.present(&mut conn, window)?;
                    }
                    continue;
                },""")
