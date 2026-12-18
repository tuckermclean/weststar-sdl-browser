// SPDX-License-Identifier: GPL-3.0-or-later
include!("h02-common.rs");
fn h02_benchmark(source: &str) -> Result<(), String> {
    let start = std::time::Instant::now();
    let mut fb = h02_open()?;
    let url = resolve_url(source);
    let (_session, state) = load_x11_page(&url, 640)?;
    let cs = chrome::ChromeState { url: url.as_str(), edit: None, status: "H02", loading: false,
        throbber_frame: 0, can_go_back: false, can_go_forward: false };
    let end = x11_max_scroll(state.doc_height, chrome::layout(640,480).viewport.h);
    if end == 0 { return Err("H02 fixture is not scrollable".into()); }
    h02_frame(&mut fb, compose_chrome_window(&state,640,480,0,&cs),
              "first",start,[0,119,204])?;
    for (stage, scroll, rgb) in [("bottom",end,[245,166,35]), ("back",0,[0,119,204])] {
        let t = std::time::Instant::now();
        h02_frame(&mut fb, compose_chrome_window(&state,640,480,scroll,&cs),stage,t,rgb)?;
    }
    // Explicitly retain the same session over all scrolls, as in the GUI.
    drop(_session);
    Ok(())
}
