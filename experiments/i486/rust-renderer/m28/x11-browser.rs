// The input thread owns editable chrome and acknowledges navigation immediately.
// Only the browser thread owns History, performs requests and enters Weststar.
enum Navigation {
    Back,
    Forward,
    Reload,
    Address(String),
}

enum BrowserInput {
    Navigate(Navigation),
    Page(XIntent),
    Zoom(i16),
    Wheel { x: i32, y: i32, dx: i32, dy: i32 },
    Pan { x: Option<u32>, y: Option<u32> },
    FormKey(protolith::x11::Key, bool),
}

struct BrowserChrome {
    width: u32,
    height: u32,
    url: String,
    edit: AddressEdit,
    select_all: bool,
    status: String,
    back: bool,
    forward: bool,
    navigating: bool,
    notice: Option<&'static str>,
}

impl BrowserChrome {
    fn new(app: &App, width: u32, height: u32) -> Self {
        Self {
            width, height, url: app.history.current().as_str().into(),
            edit: AddressEdit::default(), select_all: false, status: "Opening document".into(),
            back: false, forward: false, navigating: true, notice: None,
        }
    }

    fn draw(&self, conn: &mut Connection, window: WindowId) -> R<()> {
        use stele::surface::{Color, Surface, TextRun};
        let layout = chrome::layout(self.width, self.height);
        let mut packed = layout;
        packed.status.y = layout.top.h as i32;
        let state = chrome::ChromeState {
            url: &self.url,
            edit: self.edit.focused.then_some((self.edit.buffer.as_str(), self.edit.cursor)),
            status: self.notice.unwrap_or(&self.status), loading: self.navigating,
            throbber_frame: 0, can_go_back: self.back && !self.navigating,
            can_go_forward: self.forward && !self.navigating,
        };
        let mut surface = MemSurface::white_canvas(self.width, layout.top.h + layout.status.h);
        chrome::draw(&mut surface, &packed, &state);
        if self.navigating && packed.reload.w > 0 {
            surface.fill_rect(packed.reload, Color::rgb(212, 212, 212));
            surface.draw_text(&TextRun {
                text: "R", x: packed.reload.x + (packed.reload.w as i32 - 8) / 2,
                baseline: packed.reload.y + 14, size_px: 14.0,
                color: Color::rgb(160, 160, 160),
                weight: stele::style::computed::FontWeight::Normal,
            });
        }
        let stride = self.width as usize * 4;
        for (source, target) in [(packed.top, layout.top), (packed.status, layout.status)] {
            let start = source.y as usize * stride;
            let bytes = &surface.bytes()[start..start + source.h as usize * stride];
            let frame = protolith::Frame::rgba8(bytes, self.width, source.h).map_err(err)?;
            conn.present_at(window, &frame, target.x, target.y).map_err(err)?;
        }
        Ok(())
    }

    fn navigate(&mut self, command: Navigation) -> Option<BrowserInput> {
        if self.navigating {
            return None;
        }
        self.navigating = true;
        self.status = "Opening document".into();
        Some(BrowserInput::Navigate(command))
    }

    fn input(&mut self, event: &Event, form_focused: bool) -> (Option<BrowserInput>, bool) {
        use protolith::x11::Key;
        let layout = chrome::layout(self.width, self.height);
        if let Event::Key { key, modifiers, pressed: true, .. } = event {
            if modifiers.ctrl && matches!(key, Key::Character('l' | 'L')) {
                self.edit.focus(&self.url);
                self.select_all = true;
                return (None, true);
            }
            if modifiers.ctrl && self.edit.focused && matches!(key, Key::Character('a' | 'A')) {
                self.select_all = true;
                return (None, true);
            }
            if modifiers.ctrl {
                let zoom = match key {
                    Key::Character('+' | '=') => Some(25),
                    Key::Character('-' | '_') => Some(-25),
                    Key::Character('0') => Some(0),
                    _ => None,
                };
                if let Some(step) = zoom {
                    return ((!self.navigating).then_some(BrowserInput::Zoom(step)), false);
                }
            }
            if modifiers.alt && matches!(key, Key::Left | Key::Right) {
                let command = if *key == Key::Left && self.back { Some(Navigation::Back) }
                    else if *key == Key::Right && self.forward { Some(Navigation::Forward) }
                    else { None };
                return (command.and_then(|command| self.navigate(command)), true);
            }
            if form_focused && !self.edit.focused && !modifiers.ctrl && !modifiers.alt
                && matches!(key, Key::Character(_) | Key::Backspace | Key::Delete | Key::Left
                    | Key::Right | Key::Home | Key::End | Key::Enter | Key::Tab | Key::Escape)
            {
                return (Some(BrowserInput::FormKey(*key, modifiers.shift)), false);
            }
            if !self.edit.focused && !modifiers.ctrl && !modifiers.alt {
                if let Key::Left | Key::Right = key {
                    let dx = if *key == Key::Left { -60 } else { 60 };
                    return (Some(BrowserInput::Wheel { x: -1, y: -1, dx, dy: 0 }), false);
                }
                if *key == Key::Tab {
                    return (Some(BrowserInput::FormKey(*key, modifiers.shift)), false);
                }
            }
        }
        if let Event::Scroll { x, y, dx, dy, modifiers, .. } = *event {
            if modifiers.ctrl && dy != 0 {
                return ((!self.navigating).then_some(BrowserInput::Zoom(-dy.signum() as i16 * 25)), false);
            }
            let (dx, dy) = if modifiers.shift { (dx.saturating_add(dy), 0) } else { (dx, dy) };
            let step = X11_LINE_SCROLL as i32;
            return ((x11_point_in_rect(layout.viewport, x as i16, y as i16))
                .then_some(BrowserInput::Wheel {
                    x, y, dx: dx.saturating_mul(step), dy: dy.saturating_mul(step),
                }), false);
        }
        let result = match classify_x11_intent(event, self.height, self.edit.focused) {
            Some(XIntent::Click { x, y }) => {
                if x11_point_in_rect(layout.address, x, y) {
                    if !self.edit.focused { self.edit.focus(&self.url); self.select_all = false; }
                    return (None, true);
                }
                let was_editing = self.edit.focused;
                self.edit.blur();
                self.select_all = false;
                if x11_point_in_rect(layout.back, x, y) && self.back {
                    return (self.navigate(Navigation::Back), true);
                }
                if x11_point_in_rect(layout.forward, x, y) && self.forward {
                    return (self.navigate(Navigation::Forward), true);
                }
                if x11_point_in_rect(layout.reload, x, y) {
                    return (self.navigate(Navigation::Reload), true);
                }
                if x11_point_in_rect(layout.attest, x, y) {
                    self.notice = Some("Weststar renderer");
                    return (None, true);
                }
                if !self.navigating && x11_point_in_rect(layout.viewport, x, y) {
                    return (Some(BrowserInput::Page(XIntent::Click { x, y })), was_editing);
                }
                return (None, was_editing);
            }
            Some(XIntent::Edit(EditIntent::Commit)) => {
                if self.navigating { return (None, false); }
                let raw = self.edit.commit();
                return (raw.and_then(|raw| self.navigate(Navigation::Address(raw))), true);
            }
            Some(XIntent::Edit(op)) => {
                if std::mem::take(&mut self.select_all) {
                    match op {
                        EditIntent::Insert(_) => self.edit.focus(""),
                        EditIntent::Backspace | EditIntent::Delete => {
                            self.edit.focus("");
                            return (None, true);
                        }
                        EditIntent::Left => {
                            self.edit.move_home();
                            return (None, true);
                        }
                        EditIntent::Right => {
                            self.edit.move_end();
                            return (None, true);
                        }
                        _ => {}
                    }
                }
                edit_buffer(&mut self.edit, op);
                return (None, true);
            }
            Some(XIntent::Reload) => return (self.navigate(Navigation::Reload), true),
            Some(XIntent::Resize { w, h }) if viewport_fits(w as u32, h as u32) => {
                self.width = w as u32;
                self.height = h as u32;
                return (Some(BrowserInput::Page(XIntent::Resize { w, h })), true);
            }
            Some(intent @ (XIntent::Quit | XIntent::ScrollBy(_))) => Some(BrowserInput::Page(intent)),
            _ => None,
        };
        (result, false)
    }
}

fn edit_buffer(edit: &mut AddressEdit, op: EditIntent) {
    match op {
        EditIntent::Insert(c) => edit.insert_char(c),
        EditIntent::Backspace => edit.backspace(),
        EditIntent::Delete => edit.delete_forward(),
        EditIntent::Left => edit.move_left(),
        EditIntent::Right => edit.move_right(),
        EditIntent::Home => edit.move_home(),
        EditIntent::End => edit.move_end(),
        EditIntent::Cancel => edit.blur(),
        EditIntent::Commit => {}
    }
}

// Leave room for viewport pixels, the X backing pixmap, and a band surface
// while keeping the ordinary 486-sized window on its existing memory path.
fn viewport_fits(w: u32, h: u32) -> bool {
    w > 0 && (64..=MAX_PAINT_ROWS as u32).contains(&h)
        && u64::from(w) * u64::from(h) <= 3840 * 2160
        && w <= 32767
}

fn asset_name(url: &Url) -> String {
    url.path().rsplit('/').next().unwrap_or("").chars()
        .filter(|c| !c.is_control()).take(80).collect()
}

impl X11Shared {
    fn resource_status(&self, status: String) {
        let mut input = self.input.lock().unwrap();
        input.chrome.status = status;
        input.chrome.notice = None;
        let _ = input.chrome.draw(&mut self.conn.lock().unwrap(), self.window);
    }
}
