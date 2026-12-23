use std::cell::{Cell, RefCell};
use std::collections::VecDeque;
use std::sync::{Arc, Condvar, Mutex};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{Duration, Instant};
use protolith::x11::{Connection, Event, WindowId, WindowOptions};

const MAX_PAINT_ROWS: usize = 4096;

#[derive(Clone, Copy, PartialEq)]
struct ShownView {
    viewport: Rect,
    x: u32,
    y: u32,
}

#[derive(Clone, Copy)]
struct PaintTarget {
    shown: ShownView,
    previous_y: i32,
    shiftable: bool,
}

struct X11Input {
    events: VecDeque<(BrowserInput, u32)>,
    chrome: BrowserChrome,
    bars: Scrollbars,
    form_focused: bool,
    page_press_pending: bool,
    shown: Option<ShownView>,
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
            shown: None, closed: false, error: None,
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

    fn paint(&self, viewport: Rect, reset: bool, progressive: bool) -> X11Paint<'_> {
        if reset { self.shared.input.lock().unwrap().shown = None; }
        X11Paint {
            ui: self, epoch: self.observed_epoch.get(), viewport, progressive,
            target: Cell::new(None), changed: RefCell::new([false; MAX_PAINT_ROWS]),
            first_band: Cell::new(true),
        }
    }

    fn visible(&self, viewport: Rect) -> Option<(u32, u32)> {
        self.shared.input.lock().unwrap().shown
            .filter(|shown| shown.viewport == viewport).map(|shown| (shown.x, shown.y))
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
    progressive: bool,
    target: Cell<Option<PaintTarget>>,
    changed: RefCell<[bool; MAX_PAINT_ROWS]>,
    first_band: Cell<bool>,
}

impl X11Paint<'_> {
    fn current(&self) -> bool {
        self.epoch == self.ui.shared.epoch.load(Ordering::Acquire)
    }

    fn position(&self, y: u32, x: u32, previous_y: i32, shiftable: bool) {
        self.target.set(Some(PaintTarget {
            shown: ShownView { viewport: self.viewport, x, y }, previous_y, shiftable,
        }));
    }

    fn upload(&self, rgb: &[u8], width: u32, top: u32, rows: u32) -> R<()> {
        if self.progressive {
            for y in (top..top + rows).step_by(32) {
                let count = (top + rows - y).min(32);
                let shared = &self.ui.shared;
                let _input = shared.input.lock().unwrap();
                if !self.current() { return Ok(()); }
                let mut conn = shared.conn.lock().unwrap();
                let stride = width as usize * 3;
                let data = &rgb[y as usize * stride..(y + count) as usize * stride];
                conn.present_rgb_at(shared.window, data, protolith::Rect::new(
                    self.viewport.x, self.viewport.y + y as i32, width, count)).map_err(err)?;
            }
        }
        self.changed.borrow_mut()[top as usize..(top + rows) as usize].fill(true);
        if !self.progressive && self.first_band.replace(false)
            && std::env::var_os("M15_PROFILE").is_some() {
            if let Some(target) = self.target.get() {
                eprintln!("M33 BAND_READY y={} top={top} rows={rows}", target.shown.y);
            }
        }
        Ok(())
    }

    fn complete(&self, view: &View) -> R<bool> {
        let start = Instant::now();
        let shared = &self.ui.shared;
        let mut input = shared.input.lock().unwrap();
        if !self.current() { return Ok(false); }
        let Some(target) = self.target.get() else { return Ok(false); };
        let vp = self.viewport;
        let h = vp.h as usize;
        let mut dirty = self.changed.borrow_mut();
        let mut bars = Scrollbars::for_view(vp, view, input.bars.drag);
        let old_hbar = input.bars.horizontal.map(|b| b.rect);
        let old_vbar = input.bars.vertical.map(|b| b.rect);
        let same_bars = old_hbar == bars.horizontal.map(|b| b.rect)
            && old_vbar == bars.vertical.map(|b| b.rect);
        let prior = input.shown.filter(|s| s.viewport == vp && s.x == target.shown.x
            && s.y as i32 == target.previous_y);
        let delta = target.shown.y as i32 - target.previous_y;
        let content_h = old_hbar.map_or(vp.h, |bar| vp.h - bar.h) as usize;
        let shift = !self.progressive && same_bars && prior.is_some() && target.shiftable
            && delta != 0 && (delta.unsigned_abs() as usize) < content_h;
        let mut conn = shared.conn.lock().unwrap();
        if shift {
            let unfilled = delta.unsigned_abs() as usize;
            conn.stage_scroll(shared.window, x11_rect(Rect { h: content_h as u32, ..vp }),
                              0, -delta).map_err(err)?;
            if delta > 0 {
                dirty[content_h - unfilled..h].fill(true);
            } else {
                dirty[..unfilled].fill(true);
                dirty[content_h..h].fill(true);
            }
        } else if self.progressive {
            for row in &mut dirty[..h] { *row = !*row; }
        } else if prior.is_none() || delta != 0 || !same_bars {
            dirty[..h].fill(true);
        }

        let stride = vp.w as usize * 3;
        let mut first = h;
        let mut last = 0;
        let mut uploaded = 0;
        let mut y = 0;
        while y < h {
            if !dirty[y] { y += 1; continue; }
            let top = y;
            let limit = (top + 32).min(h);
            while y < limit && dirty[y] { y += 1; }
            let count = y - top;
            conn.stage_rgb_at(shared.window, &view.rgb[top * stride..y * stride],
                              protolith::Rect::new(vp.x, vp.y + top as i32, vp.w, count as u32)).map_err(err)?;
            first = first.min(top);
            last = y;
            uploaded += count;
        }

        let bars_changed = bars.horizontal != input.bars.horizontal || bars.vertical != input.bars.vertical;
        // Paint over the upload and publish the rails with the page in the
        // same CopyArea. A same-position image update can copy just its damage.
        if shift || bars_changed || (uploaded != 0 && (bars.horizontal.is_some() || bars.vertical.is_some())) {
            bars.stage(&mut conn, shared.window)?;
            if shift || bars.vertical.is_some() || bars_changed {
                first = 0;
                last = h;
            } else if bars.horizontal.is_some() {
                first = first.min(content_h);
                last = h;
            }
        }
        if first < last {
            conn.publish_area(shared.window, protolith::Rect::new(vp.x, vp.y + first as i32,
                                                                 vp.w, (last - first) as u32)).map_err(err)?;
        }
        if !same_bars { bars.drag = None; }
        input.bars = bars;
        input.shown = Some(target.shown);
        if std::env::var_os("M15_PROFILE").is_some() {
            eprintln!("M33 FRAME y={} upload_rows={uploaded} shift={} us={}",
                      view.scroll, i32::from(shift), start.elapsed().as_micros());
        }
        Ok(true)
    }
}

fn x11_rect(rect: Rect) -> protolith::Rect {
    protolith::Rect::new(rect.x, rect.y, rect.w, rect.h)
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
            let epoch = shared.epoch.fetch_add(1, Ordering::AcqRel).wrapping_add(1);
            match (input.events.back_mut(), action) {
                (Some((BrowserInput::Page(XIntent::ScrollBy(prior)), stamp)),
                    BrowserInput::Page(XIntent::ScrollBy(delta))) => {
                    *prior = prior.saturating_add(delta);
                    *stamp = epoch;
                }
                (Some((BrowserInput::Wheel { x, y, dx, dy }, stamp)),
                    BrowserInput::Wheel { x: next_x, y: next_y, dx: next_dx, dy: next_dy })
                    if (*x, *y) == (next_x, next_y) &&
                        (dx.signum(), dy.signum()) == (next_dx.signum(), next_dy.signum()) =>
                {
                    *dx = dx.saturating_add(next_dx);
                    *dy = dy.saturating_add(next_dy);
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
