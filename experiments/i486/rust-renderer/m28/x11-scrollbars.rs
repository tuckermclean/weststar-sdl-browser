const SCROLLBAR_SIZE: u32 = 11;

#[derive(Clone, Copy)]
struct AxisBar {
    rect: Rect,
    vertical: bool,
    offset: u32,
    max: u32,
}

impl AxisBar {
    fn length(self) -> u32 {
        if self.vertical { self.rect.h } else { self.rect.w }
    }

    fn thumb(self) -> (u32, u32) {
        let length = self.length();
        let size = (u64::from(length) * u64::from(length)
            / (u64::from(length) + u64::from(self.max))) as u32;
        let size = size.clamp(length.min(16), length);
        let top = (u64::from(length - size) * u64::from(self.offset) / u64::from(self.max)) as u32;
        (top, size)
    }

    fn draw(self, conn: &mut Connection, window: WindowId) -> R<()> {
        let (top, size) = self.thumb();
        let thumb = if self.vertical {
            Rect { x: self.rect.x + 1, y: self.rect.y + top as i32, w: self.rect.w - 2, h: size }
        } else {
            Rect { x: self.rect.x + top as i32, y: self.rect.y + 1, w: size, h: self.rect.h - 2 }
        };
        conn.fill_rect(window, x11_rect(self.rect), 0xe1e1e1).map_err(err)?;
        conn.fill_rect(window, x11_rect(thumb), 0x747474).map_err(err)
    }

    fn point(self, x: i32, y: i32) -> i32 {
        if self.vertical { y - self.rect.y } else { x - self.rect.x }
    }

    fn target(self, point: i32, grab: i32) -> u32 {
        let (_, size) = self.thumb();
        let travel = self.length() - size;
        if travel == 0 { return 0; }
        (i64::from((point - grab).clamp(0, travel as i32)) * i64::from(self.max)
            / i64::from(travel)) as u32
    }
}

#[derive(Default)]
struct Scrollbars {
    horizontal: Option<AxisBar>,
    vertical: Option<AxisBar>,
    drag: Option<(bool, i32)>,
    nested: bool,
}

impl Scrollbars {
    fn draw(&self, conn: &mut Connection, window: WindowId) -> R<()> {
        for bar in [self.horizontal, self.vertical].into_iter().flatten() {
            bar.draw(conn, window)?;
        }
        Ok(())
    }

    fn input(&mut self, event: &Event) -> Option<Option<(Option<u32>, Option<u32>)>> {
        use protolith::x11::MouseButton;
        let (bar, point, grab) = match *event {
            Event::Button { button: MouseButton::Left, pressed: false, .. } => {
                return self.drag.take().map(|_| None);
            }
            Event::Button { button: MouseButton::Left, pressed: true, x, y, .. } => {
                let bar = [self.horizontal, self.vertical].into_iter().flatten()
                    .find(|bar| x11_point_in_rect(bar.rect, x as i16, y as i16))?;
                let point = bar.point(x, y);
                let (top, size) = bar.thumb();
                let grab = if (top as i32..(top + size) as i32).contains(&point) {
                    self.drag = Some((bar.vertical, point - top as i32));
                    return Some(None);
                } else {
                    size as i32 / 2
                };
                self.drag = Some((bar.vertical, grab));
                (bar, point, grab)
            }
            Event::Motion { x, y, buttons, .. } if buttons.left => {
                let (vertical, grab) = self.drag?;
                let bar = if vertical { self.vertical } else { self.horizontal }?;
                (bar, bar.point(x, y), grab)
            }
            _ => return None,
        };
        let target = bar.target(point, grab);
        Some(Some(if bar.vertical { (None, Some(target)) } else { (Some(target), None) }))
    }
}

impl X11Ui {
    fn clear_page_ui(&self) {
        let mut input = self.shared.input.lock().unwrap();
        input.bars = Scrollbars::default();
        input.form_focused = false;
        input.page_press_pending = false;
    }

    fn set_scrollbars(&self, app: &App) -> R<()> {
        let mut input = self.shared.input.lock().unwrap();
        let Some(view) = &app.view else { return Ok(()); };
        if (input.chrome.width, input.chrome.height) != (app.w, app.h) { return Ok(()); }
        let vp = app.viewport();
        let max_x = view.doc_width.saturating_sub(vp.w);
        let max_y = view.doc_height.saturating_sub(vp.h);
        let extent = SCROLLBAR_SIZE;
        let horizontal = max_x > 0 && vp.h > extent && vp.w > 2 * extent;
        let vertical = max_y > 0 && vp.w > extent && vp.h > 2 * extent;
        input.bars.horizontal = horizontal.then_some(AxisBar {
            rect: Rect { x: vp.x, y: vp.y + (vp.h - extent) as i32,
                         w: vp.w - if vertical { extent } else { 0 }, h: extent },
            vertical: false, offset: view.scroll_x, max: max_x,
        });
        input.bars.vertical = vertical.then_some(AxisBar {
            rect: Rect { x: vp.x + (vp.w - extent) as i32, y: vp.y,
                         w: extent, h: vp.h - if horizontal { extent } else { 0 } },
            vertical: true, offset: view.scroll, max: max_y,
        });
        input.bars.nested = app.session.as_ref().is_some_and(|page|
            unsafe { m32_nested(page.doc) != 0 });
        input.bars.draw(&mut self.shared.conn.lock().unwrap(), self.shared.window)
    }

    fn form_focus(&self, focused: bool) {
        let mut input = self.shared.input.lock().unwrap();
        input.form_focused = focused;
        input.page_press_pending = input.events.iter().any(|(action, _)| matches!(action,
            BrowserInput::Page(XIntent::Click { .. }) | BrowserInput::FormKey(protolith::x11::Key::Tab, _)));

    }
}
