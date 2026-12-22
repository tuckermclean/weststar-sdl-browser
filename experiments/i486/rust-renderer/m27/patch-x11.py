"""Keep unchanged document pixels on the X server during navigation."""
from pathlib import Path
import hashlib
import json
import sys

root = Path(sys.argv[1])


def edit(path, before, after):
    text = path.read_text()
    if text.count(before) != 1:
        raise SystemExit(f"{path}: expected one occurrence of {before!r}")
    path.write_text(text.replace(before, after))


vendor = root / "vendor/protolith-0.1.0"
requests = vendor / "src/x11/proto/request.rs"
connection = vendor / "src/x11/connection.rs"
pixels = vendor / "src/pixel.rs"

edit(requests, "/// Encode `FreeGC` (opcode 60).", """/// Encode ChangeGC (opcode 56) with only the foreground selected.
pub fn change_foreground(gc: Xid, pixel: u32) -> Vec<u8> {
    const CHANGE_GC: u8 = 56;
    const FOREGROUND: u32 = 1 << 2;
    Req::new(CHANGE_GC, 0).u32(gc).u32(FOREGROUND).u32(pixel).finish()
}

/// Encode `FreeGC` (opcode 60).""")
edit(connection, "    fn upload(&mut self,", """    /// Fill a rectangle in the backing pixmap and live window.
    pub fn fill_rect(&mut self, window: WindowId, area: Rect, xrgb: u32) -> Result<()> {
        let state = self.state(window)?;
        let bounds = Rect::from_size(u32::from(state.width), u32::from(state.height));
        let area = area.intersect(&bounds);
        if area.is_empty() {
            return Ok(());
        }
        let (pixmap, gc) = (state.pixmap, state.gc);
        let pixel = self.pixel_format.pack(xrgb);
        self.client.send(&req::change_foreground(gc, pixel))?;
        self.client.send(&req::poly_fill_rectangle(pixmap, gc, &[area]))?;
        self.client.send(&req::change_foreground(gc, 0))?;
        self.copy_to_window(window.0, area)?;
        self.client.flush()
    }

    fn upload(&mut self,""")
edit(pixels, """                    for (d, s) in dst.chunks_exact_mut(bpp).zip(src.chunks_exact(4)) {
                        let xrgb = u32::from(s[0]) << 16 | u32::from(s[1]) << 8 | u32::from(s[2]);
                        self.store(self.pack(xrgb), d);
                    }""", """                    if fast {
                        for (d, s) in dst.chunks_exact_mut(4).zip(src.chunks_exact(4)) {
                            d.copy_from_slice(&[s[2], s[1], s[0], 0]);
                        }
                    } else if *self == PixelFormat::RGB565 {
                        for (d, s) in dst.chunks_exact_mut(2).zip(src.chunks_exact(4)) {
                            let packed = u16::from(s[0] & 0xf8) << 8
                                | u16::from(s[1] & 0xfc) << 3
                                | u16::from(s[2]) >> 3;
                            d.copy_from_slice(&packed.to_le_bytes());
                        }
                    } else {
                        for (d, s) in dst.chunks_exact_mut(bpp).zip(src.chunks_exact(4)) {
                            let xrgb = u32::from(s[0]) << 16 | u32::from(s[1]) << 8 | u32::from(s[2]);
                            self.store(self.pack(xrgb), d);
                        }
                    }""")

check_file = vendor / ".cargo-checksum.json"
checksums = json.loads(check_file.read_text())
for path in (requests, connection, pixels):
    checksums["files"][path.relative_to(vendor).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
check_file.write_text(json.dumps(checksums, separators=(",", ":")) + "\n")

shell = root / "src/bin/m13.rs"
edit(shell, """    app.present(conn,window)?;
    let (w,h)=(app.w,app.h);
    let mut publish=""", """    let (w,h)=(app.w,app.h);
    let layout = chrome::layout(w, h);
    let had_document = app.view.is_some();
    let surface = app.compose_rgb(app.history.current().as_str(), None);
    let chrome_frame = protolith::Frame::rgba8(surface.bytes(), w, h).map_err(err)?;
    if !had_document {
        conn.fill_rect(window, protolith::Rect::new(0, 0, w, h), 0xffffff).map_err(err)?;
    }
    for area in [layout.top, layout.status] {
        conn.present_rect(window, &chrome_frame,
            protolith::Rect::new(area.x, area.y, area.w, area.h)).map_err(err)?;
    }
    drop(surface);
    let mut publish=""")
edit(shell, """            Some(rows) => conn.present_rect(window, &frame, protolith::Rect::new(0, 0, w, rows)),""", """            Some(rows) => {
                let lower = (layout.viewport.y as u32 + layout.viewport.h).min(h);
                if had_document && rows < lower {
                    conn.fill_rect(window, protolith::Rect::new(0, rows as i32, w, lower - rows),
                                   0xffffff).map_err(err)?;
                }
                conn.present_rect(window, &frame, protolith::Rect::new(0, 0, w, rows))
            },""")
edit(shell, """            let a=p[3] as u16;
            let pre=""", """            let a=p[3] as u16;
            if a == 255 {
                p.swap(0, 2);
                continue;
            }
            let pre=""")
