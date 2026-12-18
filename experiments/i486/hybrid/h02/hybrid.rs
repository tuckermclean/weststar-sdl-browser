// SPDX-License-Identifier: GPL-3.0-or-later
include!("../h02-common.rs");
fn h02_benchmark(source: &str) -> Result<(), String> {
    let start = std::time::Instant::now();
    let mut fb = h02_open()?;
    let mut app = App::new(resolve_url(source),false,640,480);
    app.load()?;
    let end = app.view.as_ref().ok_or("H02 no view")?.doc_height.saturating_sub(app.viewport().h);
    if end == 0 { return Err("H02 fixture is not scrollable".into()); }
    h02_frame(&mut fb,app.compose(),"first",start,[0,119,204])?;
    for (stage, scroll, rgb) in [("bottom",end,[245,166,35]), ("back",0,[0,119,204])] {
        let t = std::time::Instant::now();
        app.reflow(scroll)?;
        h02_frame(&mut fb,app.compose(),stage,t,rgb)?;
    }
    drop(app);
    Ok(())
}
