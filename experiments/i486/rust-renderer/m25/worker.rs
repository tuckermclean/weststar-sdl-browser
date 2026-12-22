struct ImageResponse {
    pixels: Vec<u8>,
    width: u32,
    height: u32,
}

#[derive(Default)]
struct ImageWorker {
    pending: Option<(u64, std::thread::JoinHandle<Option<ImageResponse>>)>,
}

impl ImageWorker {
    fn service(&mut self, app: &mut App) -> R<bool> {
        let mut redraw = false;
        if self.pending.as_ref().is_some_and(|(_, worker)| worker.is_finished()) {
            let (ticket, worker) = self.pending.take().unwrap();
            let image = worker.join().ok().flatten();
            if let Some(page) = &app.session {
                let response = image.as_ref().map(|image| Resource {
                    data: image.pixels.as_ptr(),
                    len: image.pixels.len(),
                    width: image.width,
                    height: image.height,
                    final_url: ptr::null(),
                });
                // Only the X11 thread touches C state. A reply from a
                // previous document or viewport has no matching ticket.
                let changed = unsafe {
                    m25_finish_image(
                        page.doc, ticket, response.as_ref().map_or(ptr::null(), |r| r),
                    ) != 0
                };
                if let Some(view) = &mut app.view {
                    if changed {
                        // Keep the allocated RGB viewport and repaint its pixels.
                        let scroll = view.scroll;
                        view.needs_repaint = true;
                        app.reflow(scroll)?;
                        redraw = true;
                    }
                }
            }
        }
        if self.pending.is_some() || !app.defer_fixed_images {
            return Ok(redraw);
        }
        if let Some(page) = &app.session {
            let mut url = ptr::null();
            let ticket = unsafe { m25_next_image(page.doc, &mut url) };
            if ticket != 0 {
                let href = unsafe { CStr::from_ptr(url) }.to_str().ok().map(str::to_owned);
                let base = page.final_url.clone();
                let trusted = page.resources.trusted;
                match std::thread::Builder::new().stack_size(512 * 1024).spawn(move || {
                    let mut resources = Resources::new(base, trusted);
                    let (width, height) = resources.get(2, &href?)?;
                    Some(ImageResponse { pixels: resources.scratch, width, height })
                }) {
                    Ok(worker) => self.pending = Some((ticket, worker)),
                    Err(error) => {
                        unsafe { m25_finish_image(page.doc, ticket, ptr::null()) };
                        eprintln!("M25 image worker: {error}");
                    }
                }
            }
        }
        Ok(redraw)
    }
}
