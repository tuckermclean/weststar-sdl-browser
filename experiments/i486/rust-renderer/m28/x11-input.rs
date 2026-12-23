use std::cell::Cell;
use std::collections::VecDeque;
use std::sync::{Arc, Condvar, Mutex};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{Duration, Instant};
use protolith::x11::{Connection, Event, WindowId, WindowOptions};

const MAX_PAINT_ROWS: usize = 4096;

struct X11Shown {
    viewport: Rect,
    scroll: u32,
    rows: [bool; MAX_PAINT_ROWS],
}

impl X11Shown {
    fn at(&self, viewport: Rect, scroll: u32) -> bool {
        self.viewport == viewport && self.scroll == scroll
    }

    fn shift_rows(&mut self, scroll: u32) {
        let height = self.viewport.h as usize;
        let overlap = self.scroll.abs_diff(scroll) as usize;
        if scroll > self.scroll {
            self.rows.copy_within(overlap..height, 0);
            self.rows[height - overlap..height].fill(false);
        } else {
            self.rows.copy_within(..height - overlap, overlap);
            self.rows[..overlap].fill(false);
        }
        self.scroll = scroll;
    }
}

#[derive(Clone, Copy)]
struct X11Preview {
    viewport: Rect,
    scroll: u32,
    max_scroll: u32,
    shiftable: bool,
}

struct X11Input {
    events: VecDeque<(BrowserInput, u32)>,
    chrome: BrowserChrome,
    bars: Scrollbars,
    form_focused: bool,
    page_press_pending: bool,
    preview: Option<X11Preview>,
    shown: Option<X11Shown>,
    closed: bool,
    error: Option<String>,
}

// Take the input lock before the connection whenever both are needed.
// Only the browser thread enters the document engine.
struct X11Shared {
    conn: Mutex<Connection>,
    input: Mutex<X11Input>,
    ready: Condvar,
    epoch: AtomicU32,
    window: WindowId,
}

struct X11Ui {
    shared: Arc<X11Shared>,
    reader: Option<std::thread::JoinHandle<()>>,
    observed_epoch: Cell<u32>,
}

impl X11Ui {
    fn open(app: &App) -> R<(Self, (u32, u32))> {
        let mut conn = Connection::open().map_err(err)?;
        let (w, h) = (app.w, app.h);
        let window = conn.create_window(WindowOptions::new(w, h)
            .title("Stele / Weststar M13").class("stele-weststar", "SteleWeststar").visible(false))
            .map_err(err)?;
        let mut chrome = BrowserChrome::new(app, w, h);
        greet_x11(&mut conn, window, w, h)?;
        chrome.draw(&mut conn, window)?;
        conn.show(window).map_err(err)?;
        let mut startup = VecDeque::new();
        let size = if conn.has_window_manager() {
            initial_x11_size(&mut conn, window, (w, h), &mut startup)?
        } else {
            (w, h)
        };
        if size != (w, h) {
            greet_x11(&mut conn, window, size.0, size.1)?;
        }
        (chrome.width, chrome.height) = size;
        chrome.draw(&mut conn, window)?;
        let mut input = X11Input {
            events: VecDeque::new(), chrome, bars: Scrollbars::default(), form_focused: false, page_press_pending: false,
            preview: None, shown: None, closed: false, error: None,
        };
        for event in startup {
            if let (Some(action), _) = input.chrome.input(&event, false) {
                input.events.push_back((action, 0));
            }
        }
        input.chrome.draw(&mut conn, window)?;
        let shared = Arc::new(X11Shared {
            conn: Mutex::new(conn), input: Mutex::new(input),
            ready: Condvar::new(), epoch: AtomicU32::new(0), window,
        });
        let input_shared = Arc::clone(&shared);
        let reader = std::thread::Builder::new().name("Weststar X11".into())
            .spawn(move || {
                if let Err(error) = read_x11_input(&input_shared) {
                    let mut input = input_shared.input.lock().unwrap();
                    input.error = Some(error);
                    input_shared.epoch.fetch_add(1, Ordering::Release);
                    input_shared.ready.notify_all();
                }
            }).map_err(err)?;
        Ok((Self { shared, reader: Some(reader), observed_epoch: Cell::new(0) }, size))
    }

    fn event(&self, timeout: Option<Duration>) -> R<Option<BrowserInput>> {
        let guard = self.shared.input.lock().unwrap();
        let ready = |input: &mut X11Input| input.events.is_empty() && input.error.is_none();
        let mut input = match timeout {
            Some(timeout) => self.shared.ready.wait_timeout_while(guard, timeout, ready).unwrap().0,
            None => self.shared.ready.wait_while(guard, ready).unwrap(),
        };
        if let Some(error) = &input.error { return Err(error.clone()); }
        Ok(input.events.pop_front().map(|(event, epoch)| {
            self.observed_epoch.set(epoch);
            event
        }))
    }

    fn draw(&self, draw: impl FnOnce(&mut Connection) -> R<()>) -> R<()> {
        draw(&mut self.shared.conn.lock().unwrap())
    }

    fn state(&self, app: &App, url: &str) -> R<()> {
        let mut input = self.shared.input.lock().unwrap();
        input.chrome.url = url.into();
        input.chrome.back = app.history.can_go_back();
        input.chrome.forward = app.history.can_go_forward();
        input.chrome.status.clone_from(&app.status);
        input.chrome.notice = None;
        input.chrome.draw(&mut self.shared.conn.lock().unwrap(), self.shared.window)
    }

    fn finish_navigation(&self) -> R<()> {
        let mut input = self.shared.input.lock().unwrap();
        input.chrome.navigating = false;
        input.chrome.draw(&mut self.shared.conn.lock().unwrap(), self.shared.window)
    }

    fn begin_page_navigation(&self) -> bool {
        let mut input = self.shared.input.lock().unwrap();
        if input.chrome.navigating { return false; }
        input.chrome.navigating = true;
        input.bars = Scrollbars::default();
        true
    }

    fn paint(&self, viewport: Rect, reset: bool) -> X11Paint<'_> {
        let mut input = self.shared.input.lock().unwrap();
        input.preview = None;
        if reset { input.shown = None; }
        X11Paint { ui: self, epoch: self.observed_epoch.get(), viewport }
    }
}

fn greet_x11(conn: &mut Connection, window: WindowId, width: u32, height: u32) -> R<()> {
    conn.fill_rect(window, protolith::Rect::from_size(width, height), 0xffffff).map_err(err)?;
    draw_startup_notice(conn, window, chrome::layout(width, height).viewport, "Opening document")
}

fn initial_x11_size(conn: &mut Connection, window: WindowId, requested: (u32, u32),
                    events: &mut VecDeque<Event>) -> R<(u32, u32)> {
    let deadline = Instant::now() + Duration::from_millis(400);
    let mut quiet_since = Instant::now();
    let mut mapped = false;
    loop {
        while let Some(event) = conn.poll_event().map_err(err)? {
            if matches!(event, Event::Resized { .. }) {
                quiet_since = Instant::now();
            } else {
                events.push_back(event);
            }
        }
        if !mapped && conn.is_mapped(window).map_err(err)? {
            mapped = true;
            quiet_since = Instant::now();
        }
        if Instant::now() >= deadline || (mapped && quiet_since.elapsed() >= Duration::from_millis(24)) {
            let (width, height) = conn.window_size(window).map_err(err)?;
            return Ok(if viewport_fits(width, height) {
                (width, height)
            } else {
                requested
            });
        }
        std::thread::sleep(Duration::from_millis(8));
    }
}

impl Drop for X11Ui {
    fn drop(&mut self) {
        self.shared.input.lock().unwrap().closed = true;
        if let Some(reader) = self.reader.take() { let _ = reader.join(); }
    }
}

struct X11Paint<'a> {
    ui: &'a X11Ui,
    epoch: u32,
    viewport: Rect,
}

impl X11Paint<'_> {
    fn current(&self) -> bool {
        self.epoch == self.ui.shared.epoch.load(Ordering::Acquire)
    }

    // Preview scrolling can discard rows that the CPU still has, for example
    // when the user reverses direction before the renderer catches up.
    fn complete(&self, rgb: &[u8]) -> R<bool> {
        let height = self.viewport.h as usize;
        loop {
            let (top, end) = {
                let mut input = self.ui.shared.input.lock().unwrap();
                if !self.current() { return Ok(false); }
                let Some(preview) = input.preview else { return Ok(false); };
                if let Some(shown) = input.shown.as_ref().filter(|shown| shown.at(self.viewport, preview.scroll)) {
                    let Some(top) = shown.rows[..height].iter().position(|&row| !row) else {
                        input.preview = None;
                        return Ok(true);
                    };
                    let limit = (top + 128).min(height);
                    let end = top + shown.rows[top..limit].iter().take_while(|&&row| !row).count();
                    (top, end)
                } else {
                    (0, height.min(128))
                }
            };
            self.upload(rgb, self.viewport.w, top as u32, (end - top) as u32)?;
        }
    }

    fn position(&self, scroll: u32, max_scroll: u32, shiftable: bool) -> R<()> {
        let mut input = self.ui.shared.input.lock().unwrap();
        if !self.current() { return Ok(()); }
        let preview = X11Preview {
            viewport: self.viewport, scroll, max_scroll, shiftable,
        };
        shift_x11(&self.ui.shared, &mut input, preview)?;
        input.preview = Some(preview);
        Ok(())
    }

    fn upload(&self, rgb: &[u8], width: u32, top: u32, rows: u32) -> R<()> {
        let viewport = self.viewport;
        let shared = &self.ui.shared;
        let mut input = shared.input.lock().unwrap();
        if !self.current() { return Ok(()); }
        let Some(preview) = input.preview else { return Ok(()); };
        let mut conn = shared.conn.lock().unwrap();
        if !input.shown.as_ref().is_some_and(|shown| shown.at(viewport, preview.scroll)) {
            conn.fill_rect(shared.window, x11_rect(viewport), 0xffffff).map_err(err)?;
            input.shown = Some(X11Shown { viewport, scroll: preview.scroll, rows: [false; MAX_PAINT_ROWS] });
        }
        let stride = width as usize * 3;
        // Give the input thread a chance to acquire the small chrome and X11
        // locks between transfers, even on a high resolution software display.
        drop(conn);
        drop(input);
        for row in (top..top + rows).step_by(16) {
            let count = (top + rows - row).min(16);
            input = shared.input.lock().unwrap();
            if !self.current() { return Ok(()); }
            let bytes = &rgb[row as usize * stride..(row + count) as usize * stride];
            let dest = protolith::Rect::new(viewport.x, viewport.y + row as i32, width, count);
            shared.conn.lock().unwrap().present_rgb_at(shared.window, bytes, dest).map_err(err)?;
            input.shown.as_mut().unwrap().rows[row as usize..(row + count) as usize].fill(true);
            drop(input);
        }
        let input = shared.input.lock().unwrap();
        if self.current() {
            input.bars.draw(&mut shared.conn.lock().unwrap(), shared.window)?;
        }
        Ok(())
    }
}

impl Drop for X11Paint<'_> {
    fn drop(&mut self) { self.ui.shared.input.lock().unwrap().preview = None; }
}

fn x11_rect(rect: Rect) -> protolith::Rect {
    protolith::Rect::new(rect.x, rect.y, rect.w, rect.h)
}

fn shift_x11(shared: &X11Shared, input: &mut X11Input, preview: X11Preview) -> R<()> {
    let Some(shown) = &mut input.shown else { return Ok(()); };
    let (rect, previous) = (shown.viewport, shown.scroll);
    if !preview.shiftable || rect != preview.viewport || previous == preview.scroll {
        return Ok(());
    }
    let delta = preview.scroll as i32 - previous as i32;
    let uncovered = delta.unsigned_abs();
    // A horizontal overlay is outside the copy region. The row mask also
    // excludes it as a source, so the RGB buffer supplies that strip again.
    let content_h = input.bars.horizontal.map_or(rect.h, |bar| rect.h - bar.rect.h);
    if uncovered >= content_h { return Ok(()); }
    let content = Rect { h: content_h, ..rect };
    let start = Instant::now();
    let mut conn = shared.conn.lock().unwrap();
    conn.scroll(shared.window, x11_rect(content), 0, -delta).map_err(err)?;
    let top = if delta > 0 { content_h - uncovered } else { 0 };
    conn.fill_rect(shared.window,
        protolith::Rect::new(rect.x, rect.y + top as i32, rect.w, uncovered), 0xffffff).map_err(err)?;
    shown.rows[content_h as usize..rect.h as usize].fill(false);
    shown.shift_rows(preview.scroll);
    if delta < 0 {
        shown.rows[content_h as usize..rect.h as usize].fill(false);
    }
    if let Some(bar) = input.bars.vertical.as_mut() { bar.offset = preview.scroll; }
    input.bars.draw(&mut conn, shared.window)?;
    if std::env::var_os("M15_PROFILE").is_some() {
        eprintln!("M28 SCROLL_SHIFT y={} delta={delta} us={}", preview.scroll, start.elapsed().as_micros());
    }
    Ok(())
}

fn read_x11_input(shared: &X11Shared) -> R<()> {
    use stele::backend::x11::XIntent;
    loop {
        let event = shared.conn.lock().unwrap().poll_event().map_err(err)?;
        let mut input = shared.input.lock().unwrap();
        if input.closed { return Ok(()); }
        if let Some(event) = event {
            let (action, redraw) = if let Some(action) = input.bars.input(&event) {
                (action.map(|(x, y)| BrowserInput::Pan { x, y }), false)
            } else {
                {
                    let focused = input.form_focused || input.page_press_pending;
                    input.chrome.input(&event, focused)
                }
            };
            if redraw {
                input.chrome.draw(&mut shared.conn.lock().unwrap(), shared.window)?;
            }
            let Some(action) = action else { continue; };
            if matches!(action, BrowserInput::Page(XIntent::Click { .. }) | BrowserInput::FormKey(protolith::x11::Key::Tab, _)) {
                input.page_press_pending = true;
            }
            // Only document actions cancel a paint. Typing in chrome and
            // status updates do not throw away valid document rows.
            let next = match action {
                BrowserInput::Page(XIntent::ScrollBy(dy)) => Some(dy),
                BrowserInput::Wheel { dy, dx: 0, .. } if !input.bars.nested => Some(dy),
                BrowserInput::Pan { y: Some(y), x: None } =>
                    input.preview.map(|p| y as i32 - p.scroll as i32),
                _ => None,
            };
            if let (Some(delta), Some(mut preview)) = (next, input.preview) {
                let y = scroll_target(preview.scroll, preview.max_scroll, delta);
                if y != preview.scroll {
                    preview.scroll = y;
                    shift_x11(shared, &mut input, preview)?;
                    input.preview = Some(preview);
                }
            } else {
                input.preview = None;
            }
            let epoch = shared.epoch.fetch_add(1, Ordering::AcqRel).wrapping_add(1);
            match (input.events.back_mut(), action) {
                (Some((BrowserInput::Page(XIntent::ScrollBy(prior)), stamp)),
                    BrowserInput::Page(XIntent::ScrollBy(delta))) => {
                    *prior = prior.saturating_add(delta);
                    *stamp = epoch;
                }
                (Some((prior @ BrowserInput::Pan { .. }, stamp)), action @ BrowserInput::Pan { .. })
                | (Some((prior @ BrowserInput::Page(XIntent::Resize { .. }), stamp)),
                    action @ BrowserInput::Page(XIntent::Resize { .. })) => {
                    *prior = action;
                    *stamp = epoch;
                }
                (_, action @ BrowserInput::Navigate(_)) => {
                    input.events.retain(|(action, _)| matches!(action,
                        BrowserInput::Page(XIntent::Resize { .. } | XIntent::Quit)));
                    input.events.push_back((action, epoch));
                }
                (_, action) => input.events.push_back((action, epoch)),
            }
            shared.ready.notify_one();
        } else {
            drop(input);
            std::thread::sleep(Duration::from_millis(12));
        }
    }
}

fn scroll_target(y: u32, max: u32, delta: i32) -> u32 {
    (i64::from(y) + i64::from(delta)).clamp(0, i64::from(max)) as u32
}
