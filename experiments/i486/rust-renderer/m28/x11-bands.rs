const PAINT_INTERRUPTED: i32 = -2;
const IMAGE_RELAYOUT: i32 = -2;

unsafe extern "C" fn paint_current(ctx: *mut c_void) -> i32 {
    let progress = &*(ctx as *const BandProgress<'_>);
    i32::from(progress.ticket.is_none_or(X11Paint::current))
}

fn present_x11_chrome(app: &App, conn: &X11Ui,
                      window: protolith::x11::WindowId, url: &str) -> R<()> {
    let _ = window;
    conn.state(app, url)
}

fn present_startup(conn: &X11Ui, window: WindowId, viewport: Rect, message: &str) -> R<()> {
    conn.draw(|x| draw_startup_notice(x, window, viewport, message))
}

fn draw_startup_notice(conn: &mut Connection, window: WindowId, viewport: Rect, message: &str) -> R<()> {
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

fn draw_x11_chrome(app: &App, conn: &X11Ui, window: WindowId) -> R<()> {
    let raw = app.history.current().as_str();
    let url = if fragment(raw).is_some() {
        raw
    } else {
        app.session.as_ref().map_or(raw, |page| page.final_url.as_str())
    };
    present_x11_chrome(app, conn, window, url)
}

fn refresh(app: &mut App, conn: &X11Ui, window: WindowId, greeted: bool) -> R<()> {
    app.loading = true;
    app.status = "Fetching document".into();
    let vp = app.viewport();
    reclaim_render_memory(app, true);
    let movement = app.history_move.take();
    let restored = movement.and_then(|direction| app.history_page.take().filter(|entry|
        entry.direction == direction && &entry.url == app.history.current()));
    let leaving = !greeted && (app.request.is_some() ||
        app.displayed_url.as_ref().is_some_and(|url| url != app.history.current()));
    let back = if movement == Some(HistoryMove::Back) {
        app.memory.back.take().filter(|back| restored.is_some() && &back.url == app.history.current()
            && back.viewport == vp && back.zoom == app.zoom)
    } else {
        if leaving && app.session.as_ref().is_some_and(|page| page.allow_history) {
            save_back_screen(app, conn);
        }
        None
    };
    let keep_departing = leaving.then(|| movement.map_or(HistoryMove::Back, HistoryMove::opposite));
    release_departing_bands(app);
    conn.clear_page_ui();
    let origin = restored.as_ref().map_or((0, 0), |page| page.origin(app.zoom));
    if restored.is_some() { app.status = "Restoring saved page".into(); }
    let mut preview = false;
    if let Some(back) = back.filter(|back| !back.pixels.is_empty()) {
        conn.draw(|x| x.present_backing(window, x11_rect(vp), &back.pixels).map_err(err))?;
        preview = true;
        eprintln!("M33 BACK_PRESENT y={} bytes={}", back.y, back.pixels.len());
    }
    if !greeted && !preview && app.view.is_none() {
        conn.draw(|x| x.fill_rect(window, x11_rect(vp), 0xffffff).map_err(err))?;
        present_startup(conn, window, vp, "Opening document")?;
    }
    present_x11_chrome(app, conn, window, app.history.current().as_str())?;
    if let Err(error) = load_x11_bands(app, conn, window, origin, preview, restored, keep_departing) {
        if preview {
            app.view = None;
            app.session = None;
            app.displayed_url = None;
        }
        app.status = format!("Failed: {error}");
        eprintln!("{}", app.status);
        app.loading = false;
        draw_x11_chrome(app, conn, window)?;
        if app.view.is_none() {
            conn.draw(|x| x.fill_rect(window, x11_rect(vp), 0xffffff).map_err(err))?;
            present_startup(conn, window, vp, "Could not open the document")?;
        }
    }
    conn.finish_navigation()
}

fn load_x11_bands(app: &mut App, conn: &X11Ui, window: WindowId,
                  (restore_x, restore_y): (u32, u32), preview: bool,
                  restored: Option<HistoryPage>, keep_departing: Option<HistoryMove>) -> R<()> {
    let start = Instant::now();
    let vp = app.viewport();
    let submission = app.request.is_some();
    let mut page = if let Some(entry) = restored {
        let mut page = entry.page;
        page.resources.http = Some(app.http.clone());
        eprintln!("M34 HISTORY_RESTORE bytes={}", page.body.len());
        page
    } else {
        Session::load_request(
            app.request.take().unwrap_or_else(|| Request::get(app.history.current().clone())),
            app.trusted, Some(&mut app.http), Some(Arc::downgrade(&conn.shared)),
        )?
    };
    if submission {
        app.history.navigate(page.final_url.clone());
    }
    if let Some(direction) = keep_departing {
        app.history_page = None;
        save_departing_page(app, conn, direction);
    } else {
        app.session = None;
    }
    let had_document = app.view.take().is_some();
    app.memory.rows = 0;
    reclaim_render_memory(app, true);
    if page.allow_history {
        let used = app.history_page.as_ref().map_or(0, HistoryPage::bytes);
        let assets = page.resources.saved_assets.get_or_insert_with(Default::default);
        assets.lock().unwrap().resize(app.memory.asset_budget.saturating_sub(used));
    }
    page.resources.css_lookahead.enabled = app.memory.parallel_css;
    let ticket = conn.paint(vp, true, !preview);
    page.zoom = app.zoom;
    page.scroll_x = restore_x;
    page.cache_limit = app.memory.row_budget();
    app.status = "Applying styles and laying out page".into();
    present_x11_chrome(app, conn, window, page.final_url.as_str())?;
    page.defer_fixed_images = app.defer_fixed_images;
    if !had_document && !preview {
        present_startup(conn, window, vp, "Applying styles and laying out the page")?;
    }
    let defer = !app.defer_fixed_images && std::env::var_os("M18_DEFER_IMAGES").is_some();
    if defer { page.resources.preview = 1; }
    let legacy = std::env::var_os("M28_LEGACY_PRESENT").is_some();
    let mut painted = 0;
    let mut sink = |rgb: &[u8], width: u32, top: u32, rows: u32| -> R<()> {
        if painted == 0 && !had_document {
            let stride = width as usize * 3;
            let band = &rgb[top as usize * stride..(top + rows) as usize * stride];
            if !band.chunks_exact(3).any(|pixel| pixel != &band[..3]) {
                return Ok(());
            }
            ticket.upload(rgb, width, 0, top + rows)?;
        } else if !legacy || painted == 0 {
            ticket.upload(rgb, width, top, rows)?;
        }
        if painted == 0 && !preview {
            eprintln!("M18 FIRST_PRESENT_US {} rows={rows}", start.elapsed().as_micros());
        }
        painted += 1;
        Ok(())
    };
    let mut view = page.render_with(vp.w, vp.h, restore_y, None, None, Some((&mut sink, true, Some(&ticket))))?;
    if (legacy || painted == 0) && !view.needs_repaint {
        ticket.upload(&view.rgb, view.w, 0, view.h)?;
        if painted == 0 && !preview {
            eprintln!("M18 FIRST_PRESENT_US {} rows={}", start.elapsed().as_micros(), view.h);
        }
    }
    if defer && (page.resources.saw_images || view.needs_repaint) {
        page.close();
        if !view.needs_repaint && ticket.current() {
            eprintln!("M18 PREVIEW_PRESENT_US {}", start.elapsed().as_micros());
            page.resources.preview = 2;
            let mut overlay = |rgb: &[u8], width: u32, top: u32, rows: u32|
                ticket.upload(rgb, width, top, rows);
            view = page.render_with(vp.w, vp.h, restore_y, None, Some(view),
                                    Some((&mut overlay, true, Some(&ticket))))?;
        } else {
            view.needs_repaint = true;
        }
    }
    page.resources.preview = 0;
    page.resources.css_replay.clear();
    view.needs_repaint = view.needs_repaint || !ticket.complete(&view)?;

    let done = !view.needs_repaint;
    app.scroll_x = view.scroll_x;
    app.view = Some(view);
    app.session = Some(page);
    app.displayed_url = Some(app.history.current().clone());
    app.loading = !done;
    app.status = app.page_status();
    draw_x11_chrome(app, conn, window)?;
    if done {
        if preview {
            eprintln!("M18 FIRST_PRESENT_US {} rows={}", start.elapsed().as_micros(), vp.h);
        }
        if restore_y == 0 {
            if let Some(anchor) = fragment(app.history.current().as_str()) {
                if let Ok(y) = app.session.as_ref().unwrap().fragment_scroll(anchor) {
                    repaint_x11(app, conn, window, y, false)?;
                }
            }
        }
        draw_x11_chrome(app, conn, window)?;
        eprintln!("M28 PRESENT bands={painted}");
        eprintln!("M18 FINAL_PRESENT_US {}", start.elapsed().as_micros());
    }
    Ok(())
}

fn redraw_x11_image(app: &mut App, conn: &X11Ui, window: WindowId, damage: i32) -> R<()> {
    let vp = app.viewport();
    let (Some(page), Some(view)) = (&app.session, &mut app.view) else { return Ok(()); };
    if damage == IMAGE_RELAYOUT {
        let scroll = view.scroll;
        if unsafe { m30_relayout_images(page.doc) } == 0 {
            return refresh(app, conn, window, false);
        }
        view.pending_rows.fill(1);
        view.needs_repaint = true;
        repaint_x11(app, conn, window, scroll, true)?;
        eprintln!("M30 IMAGE_LAYOUT");
        return Ok(());
    }
    let ticket = conn.paint(vp, false, false);
    ticket.position(view.scroll, view.scroll_x,
                    if view.needs_repaint { -1 } else { view.scroll as i32 }, false);
    let mut sink = |rgb: &[u8], width: u32, top: u32, rows: u32|
        ticket.upload(rgb, width, top, rows);
    let mut progress = BandProgress {
        sink: &mut sink, width: view.w, all: true, error: None, ticket: Some(&ticket),
    };
    let damage = if std::env::var_os("M28_FULL_IMAGE_REDRAW").is_some() { -1 } else { damage };
    let mut rows = 0;
    let actual = unsafe {
        m29_paint(page.doc, view.scroll as i32, view.scroll as i32, view.rgb.as_mut_ptr(), view.rgb.len(),
            &mut rows, band_ready, (&mut progress as *mut BandProgress<'_>).cast(), damage,
            paint_current, view.pending_rows.as_mut_ptr())
    };
    if let Some(error) = progress.error { return Err(error); }
    if actual == PAINT_INTERRUPTED || (actual == view.scroll as i32 && !ticket.complete(view)?) {
        view.needs_repaint = true;
        eprintln!("M29 IMAGE_INTERRUPTED y={}", view.scroll);
    } else if actual == view.scroll as i32 {
        eprintln!("M28 IMAGE_DAMAGE rows={rows}");
    } else {
        return Err("image repaint failed".into());
    }
    Ok(())
}

fn repaint_x11(app: &mut App, conn: &X11Ui, window: WindowId, scroll: u32, reset: bool) -> R<()> {
    let vp = app.viewport();
    let Some(page) = &mut app.session else { return Ok(()); };
    page.zoom = app.zoom;
    page.scroll_x = app.scroll_x;
    if reset && (page.dims != (vp.w, vp.h) || page.opened_zoom != page.zoom) {
        conn.shared.resource_status(format!("Laying out page | Zoom {}%", app.zoom));
        conn.shared.input.lock().unwrap().bars = Scrollbars::default();
    }
    let start = Instant::now();
    let ticket = conn.paint(vp, reset, false);
    let mut sink = |rgb: &[u8], width: u32, top: u32, rows: u32|
        ticket.upload(rgb, width, top, rows);
    let result = page.render_with(vp.w, vp.h, scroll, None, app.view.take(),
                                  Some((&mut sink, true, Some(&ticket))));
    let mut view = match result {
        Ok(view) => view,
        Err(error) => {
            app.status = error;
            app.loading = false;
            return draw_x11_chrome(app, conn, window);
        }
    };
    view.needs_repaint = view.needs_repaint || !ticket.complete(&view)?;
    let (done, y) = (!view.needs_repaint, view.scroll);
    app.scroll_x = view.scroll_x;
    app.view = Some(view);
    app.loading = !done;
    app.status = app.page_status();
    draw_x11_chrome(app, conn, window)?;
    if done {
        if std::env::var_os("M15_PROFILE").is_some() {
            eprintln!("M28 SCROLL_PRESENT y={y} us={}", start.elapsed().as_micros());
        }
    }
    Ok(())
}

fn same_document_x11(app: &mut App, conn: &X11Ui, window: WindowId) -> R<bool> {
    let Some(page) = &app.session else { return Ok(false); };
    let raw = app.history.current().as_str();
    if without_fragment(raw) != without_fragment(page.final_url.as_str()) { return Ok(false); }
    let y = page.fragment_scroll(fragment(raw).unwrap_or(""))?;
    repaint_x11(app, conn, window, y, false)?;
    app.displayed_url = Some(app.history.current().clone());
    Ok(true)
}
