#[repr(C)]
#[derive(Clone, Copy, Default)]
struct PixelSpan {
    left: u16,
    right: u16,
    far_left: u16,
    far_right: u16,
}

impl PixelSpan {
    fn range(self, far: bool, width: u32) -> (u32, u32) {
        let (left, right) = if far { (self.far_left, self.far_right) } else { (self.left, self.right) };
        (u32::from(left), u32::from(right).min(width))
    }
}

unsafe extern "C" fn pixel_paint_current(ctx: *mut c_void) -> i32 {
    i32::from((&*(ctx as *const X11Paint<'_>)).current())
}

// The RGB viewport represents the last committed backing pixmap. Use
// its pixels as the reference only at the same geometry and position.
fn repaint_x11_pixels(app: &mut App, conn: &X11Ui, window: WindowId, image_damage: i32) -> R<bool> {
    let vp = app.viewport();
    let (Some(page), Some(view)) = (&app.session, &mut app.view) else { return Ok(false); };
    let scroll = view.scroll as i32;
    let shown = ShownView { viewport: vp, x: view.scroll_x, y: view.scroll };
    let shared = &conn.shared;
    if view.needs_repaint || view.pending_rows[..view.h as usize].iter().any(|row| *row != 0)
        || (view.w, view.h) != (vp.w, vp.h)
        || unsafe { m13_height(page.doc) } != view.doc_height as i32
        || unsafe { m32_width(page.doc) } != view.doc_width as i32
        || unsafe { m37_viewport_interaction(page.doc) } != view.interaction
        || shared.input.lock().unwrap().shown != Some(shown)
    {
        return Ok(false);
    }

    let start = Instant::now();
    let mut pixels = vec![PixelSpan::default(); view.h as usize];
    let ticket = conn.paint(vp, false, false);
    let actual = unsafe {
        m41_paint_pixels(page.doc, scroll, view.rgb.as_mut_ptr(), view.rgb.len(), image_damage,
                         pixel_paint_current, (&ticket as *const X11Paint<'_>).cast_mut().cast(),
                         view.pending_rows.as_mut_ptr(), pixels.as_mut_ptr())
    };

    let mut input = shared.input.lock().unwrap();
    if actual != scroll || !ticket.current() || input.shown != Some(shown) {
        // The cancelled paint can have changed RAM while the X backing
        // is still showing the last complete frame. Retry from a full paint.
        view.pending_rows.fill(1);
        view.needs_repaint = true;
        input.shown = None;
        if actual < 0 && actual != PAINT_INTERRUPTED {
            return Err("pixel damage paint failed".into());
        }
        return Ok(true);
    }

    let width = input.bars.vertical.map_or(vp.w, |bar| (bar.rect.x - vp.x) as u32);
    let height = input.bars.horizontal.map_or(vp.h, |bar| (bar.rect.y - vp.y) as u32);
    let stride = vp.w as usize * 3;
    let mut x11 = shared.conn.lock().unwrap();
    let mut compact = Vec::new();
    let mut uploaded = 0;
    let mut rows = 0;
    let mut rects = 0;
    for far in [false, true] {
        let mut y = 0;
        while y < height as usize {
            let (left, right) = pixels[y].range(far, width);
            if left >= right {
                y += 1;
                continue;
            }
            let top = y;
            y += 1;
            // Merge matching ranges into an X11 rectangle. The cap lets us
            // use a compact row buffer on wide, high-resolution windows.
            while y < (top + 32).min(height as usize) && pixels[y].range(far, width) == (left, right) {
                y += 1;
            }
            let count = y - top;
            let area = protolith::Rect::new(vp.x + left as i32, vp.y + top as i32, right - left, count as u32);
            if left == 0 && right == vp.w {
                x11.present_rgb_at(window, &view.rgb[top * stride..y * stride], area).map_err(err)?;
            } else {
                compact.clear();
                for row in top..y {
                    compact.extend_from_slice(&view.rgb[row * stride + left as usize * 3..
                                                        row * stride + right as usize * 3]);
                }
                x11.present_rgb_at(window, &compact, area).map_err(err)?;
            }
            uploaded += (right - left) as usize * count;
            if !far { rows += count; }
            rects += 1;
        }
    }
    if std::env::var_os("M15_PROFILE").is_some() {
        eprintln!("M41 DAMAGE pixels={uploaded} rows={rows} rects={rects}");
        if image_damage != 0 {
            eprintln!("M28 IMAGE_DAMAGE rows={rows}");
        } else {
            eprintln!("M28 SCROLL_PRESENT y={scroll} us={}", start.elapsed().as_micros());
        }
    }
    Ok(true)
}
