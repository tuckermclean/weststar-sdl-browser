struct FormEdit {
    node: *const c_void,
    edit: AddressEdit,
}

fn focus_form(app: &mut App, conn: &X11Ui, window: WindowId, node: *const c_void) -> R<()> {
    let Some((page, view)) = app.session.as_ref().zip(app.view.as_ref()) else { return Ok(()); };
    let scroll = view.scroll;
    let value = unsafe { m32_value(node) };
    app.form = (!node.is_null()).then(|| {
        let mut edit = AddressEdit::default();
        if value.is_null() {
            edit.focus("");
        } else {
            edit.focus(&unsafe { CStr::from_ptr(value) }.to_string_lossy());
        }
        FormEdit { node, edit }
    });
    conn.form_focus(app.form.is_some());
    let caret = app.form.as_ref().map_or(0, |form| form.edit.buffer.len());
    unsafe { m32_edit(page.doc, node.cast_mut(), ptr::null(), caret); }
    repaint_x11(app, conn, window, scroll, true)
}

fn form_key(app: &mut App, conn: &X11Ui, window: WindowId,
            key: protolith::x11::Key, shift: bool) -> R<()> {
    use protolith::x11::Key;
    let Some((page, view)) = app.session.as_ref().zip(app.view.as_ref()) else { return Ok(()); };
    if key == Key::Tab {
        let node = app.form.as_ref().map_or(ptr::null(), |form| form.node);
        let next = unsafe { m32_tab(page.doc, node, i32::from(shift)) };
        return focus_form(app, conn, window, next);
    }
    let Some(form) = &mut app.form else { return Ok(()); };
    let op = match key {
        Key::Enter => {
            let node = form.node;
            return submit_form(app, conn, window, node);
        }
        Key::Escape => return focus_form(app, conn, window, ptr::null()),
        Key::Character(c) => EditIntent::Insert(c),
        Key::Backspace => EditIntent::Backspace,
        Key::Delete => EditIntent::Delete,
        Key::Left => EditIntent::Left,
        Key::Right => EditIntent::Right,
        Key::Home => EditIntent::Home,
        Key::End => EditIntent::End,
        _ => return Ok(()),
    };
    edit_buffer(&mut form.edit, op);
    let caret = form.edit.buffer.char_indices().nth(form.edit.cursor)
        .map_or(form.edit.buffer.len(), |(offset, _)| offset);
    let value = CString::new(form.edit.buffer.as_str()).map_err(err)?;
    unsafe { m32_edit(page.doc, form.node.cast_mut(), value.as_ptr(), caret); }
    repaint_x11(app, conn, window, view.scroll, true)
}

struct FormData {
    action: String,
    post: bool,
    data: Vec<u8>,
}

unsafe extern "C" fn save_form(ctx: *mut c_void, post: i32, action: *const c_char,
                              data: *const u8, len: usize) {
    let form = &mut *(ctx as *mut Option<FormData>);
    *form = Some(FormData {
        post: post != 0, action: CStr::from_ptr(action).to_string_lossy().into_owned(),
        data: std::slice::from_raw_parts(data, len).to_vec(),
    });
}

fn submit_form(app: &mut App, conn: &X11Ui, window: WindowId, node: *const c_void) -> R<()> {
    let Some(page) = &app.session else { return Ok(()); };
    let mut form: Option<FormData> = None;
    let context = (&mut form as *mut Option<FormData>).cast();
    let code = unsafe { m32_submit(page.doc, node, save_form, context) };
    let Some(FormData { action, post, data }) = form else {
        if code < 0 {
            app.status = if code == -1 { "Check the required form fields" } else {
                "This form requires a different submission format"
            }.into();
            draw_x11_chrome(app, conn, window)?;
        }
        return Ok(());
    };
    let base = &page.final_url;
    let url = if action.is_empty() { base.clone() } else { base.resolve(&action) };
    if !allowed(&url, app.trusted)
        || !matches!(url.scheme().as_str(), "http" | "https") {
        app.status = "Form requires an allowed HTTP or HTTPS destination".into();
        return draw_x11_chrome(app, conn, window);
    }
    let action = without_fragment(url.as_str());
    let request = if post {
        let mut request = Request::get(Url::new(action));
        request.method = fetch::Method::Post;
        request.headers.push(("Content-Type".into(), "application/x-www-form-urlencoded".into()));
        request.body = data;
        request
    } else {
        let path = action.split_once('?').map_or(action, |(path, _)| path);
        let query = String::from_utf8(data).map_err(err)?;
        Request::get(Url::new(format!("{path}?{query}")))
    };
    if !conn.begin_page_navigation() { return Ok(()); }
    app.form = None;
    app.scroll_x = 0;
    app.request = Some(request);
    refresh(app, conn, window, false)
}
