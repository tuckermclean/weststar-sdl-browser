struct X11Bands<'a> {
    conn: &'a mut protolith::x11::Connection,
    window: protolith::x11::WindowId,
    viewport: Rect,
}

impl X11Bands<'_> {
    fn upload(&mut self, rgb: &[u8], width: u32, top: u32, rows: u32) -> R<()> {
        let stride = width as usize * 3;
        let input = &rgb[top as usize * stride..(top + rows) as usize * stride];
        let dest = protolith::Rect::new(self.viewport.x, self.viewport.y + top as i32, width, rows);
        self.conn.present_rgb_at(self.window, input, dest).map_err(err)
    }
}

fn present_x11_chrome(app: &App, conn: &mut protolith::x11::Connection,
                      window: protolith::x11::WindowId, url: &str) -> R<()> {
    let layout = chrome::layout(app.w, app.h);
    let mut packed = layout;
    packed.status.y = layout.top.h as i32;
    let edit = app.edit.focused.then_some((app.edit.buffer.as_str(), app.edit.cursor));
    let state = chrome::ChromeState {
        url, edit, status: &app.status, loading: app.loading, throbber_frame: 0,
        can_go_back: app.history.can_go_back(), can_go_forward: app.history.can_go_forward(),
    };
    let mut surface = MemSurface::white_canvas(app.w, layout.top.h + layout.status.h);
    chrome::draw(&mut surface, &packed, &state);
    let stride = app.w as usize * 4;
    for (source, target) in [(packed.top, layout.top), (packed.status, layout.status)] {
        let start = source.y as usize * stride;
        let bytes = &surface.bytes()[start..start + source.h as usize * stride];
        let frame = protolith::Frame::rgba8(bytes, app.w, source.h).map_err(err)?;
        conn.present_at(window, &frame, target.x, target.y).map_err(err)?;
    }
    Ok(())
}

fn present_startup(conn: &mut protolith::x11::Connection,
                   window: protolith::x11::WindowId, viewport: Rect, message: &str) -> R<()> {
    use stele::surface::{Color, Surface, TextRun};
    let (width, height) = (viewport.w.min(416), viewport.h.min(52));
    if width == 0 || height == 0 {
        return Ok(());
    }
    let mut surface = MemSurface::white_canvas(width, height);
    surface.fill_rect(Rect { x: 12, y: 10, w: width.saturating_sub(24), h: 30 },
                      Color::rgb(232, 241, 248));
    surface.draw_text(&TextRun {
        text: message, x: 22, baseline: 30, size_px: 16.0,
        color: Color::rgb(28, 56, 78), weight: stele::style::computed::FontWeight::Normal,
    });
    let frame = protolith::Frame::rgba8(surface.bytes(), width, height).map_err(err)?;
    conn.present_at(window, &frame, viewport.x, viewport.y).map_err(err)
}

fn load_x11_bands(app: &mut App, conn: &mut protolith::x11::Connection,
                  window: protolith::x11::WindowId) -> R<()> {
    let start = std::time::Instant::now();
    let had_document = app.view.take().is_some();
    app.session = None;
    let mut page = Session::load(app.history.current(), app.trusted)?;
    page.defer_fixed_images = app.defer_fixed_images;
    let vp = app.viewport();
    if !had_document {
        present_startup(conn, window, vp, "Applying styles and laying out the page")?;
    }
    let mut presenter = X11Bands { conn, window, viewport: vp };
    let mut started = false;
    let mut painted = 0;
    let mut sink = |rgb: &[u8], width: u32, top: u32, rows: u32| -> R<()> {
        if !started && !had_document {
            let stride = width as usize * 3;
            let band = &rgb[top as usize * stride..(top + rows) as usize * stride];
            if !band.chunks_exact(3).any(|pixel| pixel != &band[..3]) {
                return Ok(());
            }
            presenter.upload(rgb, width, 0, top + rows)?;
        } else {
            presenter.upload(rgb, width, top, rows)?;
        }
        if !started && had_document {
            let bottom = top + rows;
            presenter.conn.fill_rect(window,
                protolith::Rect::new(vp.x, vp.y + bottom as i32, vp.w, vp.h - bottom),
                0xffffff).map_err(err)?;
        }
        painted += 1;
        if !started {
            eprintln!("M18 FIRST_PRESENT_US {} rows={rows}", start.elapsed().as_micros());
            started = true;
        }
        Ok(())
    };
    let view = page.render_with(vp.w, vp.h, 0, None, None, Some((&mut sink, true)))?;
    if painted == 0 {
        presenter.upload(&view.rgb, view.w, 0, view.h)?;
        eprintln!("M18 FIRST_PRESENT_US {} rows={}", start.elapsed().as_micros(), view.h);
    }
    drop(presenter);

    app.status = format!("Weststar | y={} / {}", view.scroll, view.doc_height);
    app.view = Some(view);
    app.session = Some(page);
    app.loading = false;
    present_x11_chrome(app, conn, window, app.session.as_ref().unwrap().final_url.as_str())?;
    eprintln!("M28 PRESENT bands={painted}");
    eprintln!("M18 FINAL_PRESENT_US {}", start.elapsed().as_micros());
    Ok(())
}

fn redraw_x11_image(app: &mut App, conn: &mut protolith::x11::Connection,
                    window: protolith::x11::WindowId, damage: i32) -> R<()> {
    let viewport = app.viewport();
    let (Some(page), Some(view)) = (&app.session, &mut app.view) else { return Ok(()); };
    let mut presenter = X11Bands { conn, window, viewport };
    let mut sink = |rgb: &[u8], width: u32, top: u32, rows: u32|
        presenter.upload(rgb, width, top, rows);
    let mut progress = BandProgress { sink: &mut sink, width: view.w, all: true, error: None };
    let damage = if std::env::var_os("M28_FULL_IMAGE_REDRAW").is_some() { -1 } else { damage };
    let mut rows = 0;
    let actual = unsafe {
        m28_repaint_image(page.doc, view.scroll as i32, view.rgb.as_mut_ptr(), view.rgb.len(),
            damage, &mut rows, band_ready, (&mut progress as *mut BandProgress<'_>).cast())
    };
    if let Some(error) = progress.error {
        return Err(error);
    }
    if actual != view.scroll as i32 {
        return Err("image repaint failed".into());
    }
    eprintln!("M28 IMAGE_DAMAGE rows={rows}");
    Ok(())
}

fn scroll_x11(app: &mut App, conn: &mut protolith::x11::Connection,
              window: protolith::x11::WindowId, step: i32) -> R<()> {
    let vp = app.viewport();
    let (Some(page), Some(old)) = (&mut app.session, &app.view) else { return Ok(()); };
    let y = (i64::from(old.scroll) + i64::from(step)).clamp(0, i64::from(old.doc_height - old.h)) as u32;
    if y == old.scroll {
        return Ok(());
    }
    let start = std::time::Instant::now();
    let shift = if (old.w, old.h) == (vp.w, vp.h) && !old.needs_repaint &&
        std::env::var_os("M14_FULL_REDRAW").is_none()
    {
        unsafe { m28_scroll_delta(page.doc, y as i32, old.scroll as i32) }
    } else {
        0
    };
    if shift != 0 {
        let area = protolith::Rect::new(vp.x, vp.y, vp.w, vp.h);
        conn.scroll(window, area, 0, -shift).map_err(err)?;
        if std::env::var_os("M15_PROFILE").is_some() {
            eprintln!("M28 SCROLL_SHIFT y={y} delta={shift} us={}", start.elapsed().as_micros());
        }
    }

    let mut presenter = X11Bands { conn, window, viewport: vp };
    let mut sink = |rgb: &[u8], width: u32, top: u32, rows: u32|
        presenter.upload(rgb, width, top, rows);
    let view = page.render_with(vp.w, vp.h, y, None, app.view.take(), Some((&mut sink, true)))?;
    app.status = format!("Weststar | y={} / {}", view.scroll, view.doc_height);
    app.view = Some(view);
    let raw = app.history.current().as_str();
    let url = if fragment(raw).is_some() {
        raw
    } else {
        app.session.as_ref().map_or(raw, |session| session.final_url.as_str())
    };
    present_x11_chrome(app, conn, window, url)?;
    if std::env::var_os("M15_PROFILE").is_some() {
        eprintln!("M28 SCROLL_PRESENT y={y} us={}", start.elapsed().as_micros());
    }
    Ok(())
}
