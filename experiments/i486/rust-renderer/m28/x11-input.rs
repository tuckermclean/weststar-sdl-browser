use std::cell::Cell;
use std::collections::VecDeque;
use std::sync::{Arc, Condvar, Mutex};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{Duration, Instant};
use protolith::x11::{Connection, Event, WindowId, WindowOptions};

const MAX_PAINT_ROWS: usize = 600;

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
    height: u32,
    address_focused: bool,
}

#[derive(Default)]
struct X11Input {
    events: VecDeque<(Event, u32)>,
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
        greet_x11(&mut conn, window, w, h)?;
        conn.show(window).map_err(err)?;
        let mut input = X11Input::default();
        let size = if conn.has_window_manager() {
            initial_x11_size(&mut conn, window, (w, h), &mut input.events)?
        } else {
            (w, h)
        };
        if size != (w, h) {
            greet_x11(&mut conn, window, size.0, size.1)?;
        }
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

    fn event(&self, timeout: Option<Duration>) -> R<Option<Event>> {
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

    fn paint(&self, viewport: Rect, reset: bool, height: u32, address_focused: bool) -> X11Paint<'_> {
        let mut input = self.shared.input.lock().unwrap();
        input.preview = None;
        if reset { input.shown = None; }
        X11Paint { ui: self, epoch: self.observed_epoch.get(), viewport, height, address_focused }
    }
}

fn greet_x11(conn: &mut Connection, window: WindowId, width: u32, height: u32) -> R<()> {
    conn.fill_rect(window, protolith::Rect::from_size(width, height), 0xffffff).map_err(err)?;
    draw_startup_notice(conn, window, chrome::layout(width, height).viewport, "Opening document")
}

fn initial_x11_size(conn: &mut Connection, window: WindowId, requested: (u32, u32),
                    events: &mut VecDeque<(Event, u32)>) -> R<(u32, u32)> {
    let deadline = Instant::now() + Duration::from_millis(400);
    let mut quiet_since = Instant::now();
    let mut mapped = false;
    loop {
        while let Some(event) = conn.poll_event().map_err(err)? {
            if matches!(event, Event::Resized { .. }) {
                quiet_since = Instant::now();
            } else {
                events.push_back((event, 0));
            }
        }
        if !mapped && conn.is_mapped(window).map_err(err)? {
            mapped = true;
            quiet_since = Instant::now();
        }
        if Instant::now() >= deadline || (mapped && quiet_since.elapsed() >= Duration::from_millis(24)) {
            let (width, height) = conn.window_size(window).map_err(err)?;
            return Ok(if (1..=800).contains(&width) && (64..=600).contains(&height) {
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
    height: u32,
    address_focused: bool,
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
            viewport: self.viewport, scroll, max_scroll, shiftable, height: self.height,
            address_focused: self.address_focused,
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
        let bytes = &rgb[top as usize * stride..(top + rows) as usize * stride];
        let dest = protolith::Rect::new(viewport.x, viewport.y + top as i32, width, rows);
        conn.present_rgb_at(shared.window, bytes, dest).map_err(err)?;
        input.shown.as_mut().unwrap().rows[top as usize..(top + rows) as usize].fill(true);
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
    if uncovered >= rect.h { return Ok(()); }
    let start = Instant::now();
    let mut conn = shared.conn.lock().unwrap();
    conn.scroll(shared.window, x11_rect(rect), 0, -delta).map_err(err)?;
    let top = if delta > 0 { rect.h - uncovered } else { 0 };
    conn.fill_rect(shared.window,
        protolith::Rect::new(rect.x, rect.y + top as i32, rect.w, uncovered), 0xffffff).map_err(err)?;
    shown.shift_rows(preview.scroll);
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
            // Exposes are handled by the X11 backing pixmap. Key releases
            // and wakes do not produce browser actions.
            if matches!(event, Event::Key { pressed: false, .. }) { continue; }
            let info = input.preview;
            let intent = classify_x11_intent(&event, info.map_or(480, |p| p.height),
                                             info.is_some_and(|p| p.address_focused));
            match intent {
                Some(XIntent::ScrollBy(delta)) => {
                    if let Some(mut preview) = info {
                        let y = scroll_target(preview.scroll, preview.max_scroll, delta);
                        if y != preview.scroll {
                            preview.scroll = y;
                            shared.epoch.fetch_add(1, Ordering::Release);
                            shift_x11(shared, &mut input, preview)?;
                            input.preview = Some(preview);
                        }
                    } else {
                        shared.epoch.fetch_add(1, Ordering::Release);
                    }
                }
                Some(XIntent::Resize { .. } | XIntent::Click { .. } | XIntent::Quit | XIntent::Reload) => {
                    shared.epoch.fetch_add(1, Ordering::Release);
                    input.preview = None;
                }
                _ => {},
            }
            input.events.push_back((event, shared.epoch.load(Ordering::Acquire)));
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
