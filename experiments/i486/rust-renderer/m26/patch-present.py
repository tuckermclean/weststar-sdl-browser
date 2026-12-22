"""Use row copies for opaque document pixels and upload the first band once."""
from pathlib import Path
import sys


def replace(source, before, after):
    if source.count(before) != 1:
        raise SystemExit(f"Expected one match for {before!r}")
    return source.replace(before, after)


shell_path = Path(sys.argv[1])
surface_path = Path(sys.argv[2])
shell = shell_path.read_text()
surface = surface_path.read_text()
surface = replace(surface, "    /// The raw RGBA8 bytes (for encoding a golden PNG).", """    /// Create a white canvas for opaque document pixels and browser chrome.
    pub fn white_canvas(width: u32, height: u32) -> Self {
        Self {
            width,
            height,
            pixels: vec![255; width as usize * height as usize * 4],
            clip: None,
        }
    }

    /// Copy an opaque RGB rectangle into a canvas before setting a clip.
    /// The source rows may extend past the right edge of the destination.
    pub fn copy_canvas_rgb(&mut self, x: u32, y: u32, width: u32, rows: u32, source: &[u8]) {
        debug_assert!(self.clip.is_none());
        if width == 0 || x >= self.width || y >= self.height {
            return;
        }
        let columns = width.min(self.width - x) as usize;
        let source_stride = width as usize * 3;
        let destination_stride = self.width as usize * 4;
        let destination_start = y as usize * destination_stride;
        let x = x as usize * 4;
        let rows = rows.min(self.height - y) as usize;
        let source = source.chunks_exact(source_stride);
        let destination = self.pixels[destination_start..].chunks_exact_mut(destination_stride);
        for (input, output) in source.zip(destination).take(rows) {
            let output = &mut output[x..x + columns * 4];
            for (rgb, rgba) in input.chunks_exact(3).zip(output.chunks_exact_mut(4)) {
                rgba[..3].copy_from_slice(rgb);
                rgba[3] = 255;
            }
        }
    }

    /// The raw RGBA8 bytes (for encoding a golden PNG).""")
shell = replace(shell, "use stele::surface::{Color, MemSurface, Rect, Surface};",
                "use stele::surface::{MemSurface, Rect};")
shell = replace(shell, """        let mut surface=MemSurface::new(self.w,self.h,Color::WHITE);
        if let Some((rgb,w,rows))=pixels{
            for y in 0..rows.min(lay.viewport.h) {
                for x in 0..w.min(lay.viewport.w) {
                    let i=((y*w+x)*3) as usize;
                    surface.put_pixel(lay.viewport.x+x as i32,lay.viewport.y+y as i32,Color::rgb(rgb[i],rgb[i+1],rgb[i+2]));
                }
            }
        }""", """        let mut surface=MemSurface::white_canvas(self.w,self.h);
        if let Some((rgb,w,rows))=pixels{
            surface.copy_canvas_rgb(lay.viewport.x as u32, lay.viewport.y as u32, w,
                                    rows.min(lay.viewport.h), rgb);
        }""")
shell = replace(shell, "publish:&mut dyn FnMut(&MemSurface)->R<()>",
                "publish:&mut dyn FnMut(&MemSurface, Option<u32>)->R<()>")
shell = replace(shell, "publish(&self.compose_rgb(&url,Some((rgb,w,rows))))?;",
                "publish(&self.compose_rgb(&url,Some((rgb,w,rows))), Some(vp.y as u32 + rows))?;")
shell = replace(shell, "publish(&self.compose_rgb(&url,Some((&view.rgb,view.w,view.h))))?;",
                "publish(&self.compose_rgb(&url,Some((&view.rgb,view.w,view.h))), None)?;")
shell = replace(shell, "publish(&self.compose())?;", "publish(&self.compose(), None)?;")
shell = replace(shell, """    let mut publish=|surface:&MemSurface|->R<()> {
        let frame=protolith::Frame::rgba8(surface.bytes(),w,h).map_err(err)?;
        conn.present(window,&frame).map_err(err)
    };""", """    let mut publish=|surface:&MemSurface, first_rows:Option<u32>|->R<()> {
        let frame=protolith::Frame::rgba8(surface.bytes(),w,h).map_err(err)?;
        match first_rows {
            Some(rows) => conn.present_rect(window, &frame, protolith::Rect::new(0, 0, w, rows)),
            None => conn.present(window, &frame),
        }.map_err(err)
    };""")
anchor = "|surface:&MemSurface|{"
if shell.count(anchor) != 2:
    raise SystemExit("Expected both non-X11 load-progress callbacks")
shell = shell.replace(anchor, "|surface:&MemSurface,_first_rows:Option<u32>|{")
shell_path.write_text(shell)
surface_path.write_text(surface)
