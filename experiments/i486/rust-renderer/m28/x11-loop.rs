fn run_x11(mut app: App) -> R<()> {
    let (conn, (w, h)) = X11Ui::open(&app)?;
    let window = conn.shared.window;
    (app.w, app.h) = (w, h);
    app.defer_fixed_images = std::env::var_os("M18_DEFER_IMAGES").is_none()
        && std::env::var_os("M25_EAGER_IMAGES").is_none();
    let mut images = ImageWorker::default();
    refresh(&mut app, &conn, window, true)?;
    loop {
        reclaim_render_memory(&mut app, false);
        let event = match conn.event(Some(Duration::ZERO))? {
            Some(event) => event,
            None => {
                if let Some(view) = app.view.as_ref().filter(|view| view.needs_repaint) {
                    let y = view.scroll;
                    repaint_x11(&mut app, &conn, window, y, false)?;
                    continue;
                }
                let damage = images.service(&mut app)?;
                let asset_status = images.pending.as_ref().map(|(_, _, name)| name.as_str());
                let status = match asset_status {
                    Some(name) if app.view.is_some() => format!("Loading image {name} | Zoom {}%", app.zoom),
                    _ if app.status.starts_with("Loading image ") => app.page_status(),
                    _ => app.status.clone(),
                };
                if status != app.status {
                    app.status = status;
                    draw_x11_chrome(&app, &conn, window)?;
                }
                if damage != 0 {
                    redraw_x11_image(&mut app, &conn, window, damage)?;
                    continue;
                }
                let timeout = Some(if images.pending.is_some() { Duration::from_millis(25) } else { MEMORY_SAMPLE });
                let Some(event) = conn.event(timeout)? else { continue; };
                event
            }
        };
        match event {
            BrowserInput::Page(XIntent::Quit) => return Ok(()),
            BrowserInput::Navigate(command) => {
                let mut use_anchor = true;
                let history_move = match &command {
                    Navigation::Back => Some(HistoryMove::Back),
                    Navigation::Forward => Some(HistoryMove::Forward),
                    _ => None,
                };
                let changed = match command {
                    Navigation::Back => app.history.back(),
                    Navigation::Forward => app.history.forward(),
                    Navigation::Reload => { use_anchor = false; true }
                    Navigation::Address(raw) => {
                        app.history.navigate(resolve_url(&normalize_address_input(&raw)));
                        true
                    }
                };
                if changed {
                    if use_anchor && same_document_x11(&mut app, &conn, window).unwrap_or(false) {
                        conn.finish_navigation()?;
                    } else {
                        app.scroll_x = 0;
                        app.form = None;
                        app.history_move = history_move;
                        refresh(&mut app, &conn, window, false)?;
                    }
                } else {
                    conn.finish_navigation()?;
                }
            }
            BrowserInput::Page(XIntent::Resize { w, h }) => {
                if (app.w, app.h) == (w as u32, h as u32) { continue; }
                (app.w, app.h) = (w as u32, h as u32);
                draw_x11_chrome(&app, &conn, window)?;
                let y = app.view.as_ref().map_or(0, |view| view.scroll);
                repaint_x11(&mut app, &conn, window, y, true)?;
            }
            BrowserInput::Zoom(step) => {
                let zoom = if step == 0 { 100 } else { (app.zoom as i16 + step).clamp(50, 200) as u32 };
                if zoom == app.zoom { continue; }
                let y = app.view.as_ref().map_or(0, |view| view.scroll * zoom / app.zoom);
                app.scroll_x = app.scroll_x * zoom / app.zoom;
                app.zoom = zoom;
                repaint_x11(&mut app, &conn, window, y, true)?;
            }
            BrowserInput::Pan { x, y } => {
                pan_x11(&mut app, &conn, window, x, y)?;
            }
            BrowserInput::Page(XIntent::ScrollBy(dy)) => {
                scroll_x11(&mut app, &conn, window, -1, -1, 0, dy)?;
            }
            BrowserInput::Wheel { x, y, dx, dy } => {
                scroll_x11(&mut app, &conn, window, x, y, dx, dy)?;
            }
            BrowserInput::Page(XIntent::Click { x, y }) => {
                conn.form_focus(app.form.is_some());
                if conn.shared.input.lock().unwrap().chrome.navigating { continue; }
                let vp = app.viewport();
                let x = (x as i32 - vp.x) as u32;
                let y = (y as i32 - vp.y) as u32;
                let Some((doc, scroll)) = app.session.as_ref().zip(app.view.as_ref())
                    .map(|(page, view)| (page.doc, view.scroll)) else { continue; };
                if conn.visible(vp) != app.view.as_ref().map(|view| (view.scroll_x, view.scroll)) {
                    continue;
                }
                let scrollbar = unsafe { m32_block_bar(doc, scroll as i32, x as i32, y as i32) };
                if scrollbar != 0 {
                    if scrollbar == 2 { repaint_x11(&mut app, &conn, window, scroll, true)?; }
                    continue;
                }
                let control = unsafe { m32_control(doc, scroll as i32, x as i32, y as i32) };
                match unsafe { m32_control_kind(control) } {
                    1 => { focus_form(&mut app, &conn, window, control)?; }
                    2 => { submit_form(&mut app, &conn, window, control)?; }
                    3 => {
                        app.form = None;
                        conn.form_focus(false);
                        unsafe { m32_check(doc, control.cast_mut()); }
                        repaint_x11(&mut app, &conn, window, scroll, true)?;
                    }
                    _ => {
                        if app.form.is_some() { focus_form(&mut app, &conn, window, ptr::null())?; }
                        match app.hit(x, y) {
                            Ok(Some(url)) if conn.begin_page_navigation() => {
                                let anchor = fragment(url.as_str()).is_some();
                                app.history.navigate(url);
                                if anchor && same_document_x11(&mut app, &conn, window).unwrap_or(false) {
                                    conn.finish_navigation()?;
                                } else {
                                    app.scroll_x = 0;
                                    refresh(&mut app, &conn, window, false)?;
                                }
                            }
                            Err(error) => {
                                app.status = error;
                                draw_x11_chrome(&app, &conn, window)?;
                            }
                            _ => {}
                        }
                    }
                }
            }
            BrowserInput::FormKey(key, shift) => {
                conn.form_focus(app.form.is_some());
                if !conn.shared.input.lock().unwrap().chrome.navigating {
                    form_key(&mut app, &conn, window, key, shift)?;
                }
            }
            BrowserInput::Page(_) => {}
        }
    }
}

fn pan_x11(app: &mut App, conn: &X11Ui, window: WindowId, x: Option<u32>, y: Option<u32>) -> R<()> {
    let Some(view) = &app.view else { return Ok(()); };
    let x = x.unwrap_or(view.scroll_x).min(view.doc_width - view.w);
    let y = y.unwrap_or(view.scroll).min(view.doc_height - view.h);
    let changed_x = x != view.scroll_x;
    if changed_x || y != view.scroll || view.needs_repaint {
        app.scroll_x = x;
        repaint_x11(app, conn, window, y, changed_x)?;
    }
    Ok(())
}

fn scroll_x11(app: &mut App, conn: &X11Ui, window: WindowId, x: i32, y: i32, dx: i32, dy: i32) -> R<()> {
    let Some(view) = &app.view else { return Ok(()); };
    let vp = app.viewport();
    if let Some(page) = &app.session {
        if x >= vp.x && y >= vp.y && unsafe {
            m32_scroll_block(page.doc, view.scroll as i32, x - vp.x, y - vp.y, dx, dy)
        } != 0 {
            return repaint_x11(app, conn, window, view.scroll, true);
        }
    }
    let x = scroll_target(view.scroll_x, view.doc_width - view.w, dx);
    let y = scroll_target(view.scroll, view.doc_height - view.h, dy);
    pan_x11(app, conn, window, Some(x), Some(y))
}
