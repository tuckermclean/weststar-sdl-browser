"""Service on-demand image requests without blocking X11 input."""

import sys
from pathlib import Path

path = Path(sys.argv[1])
source = path.read_text()


def replace(old, new):
    global source
    if source.count(old) != 1:
        raise SystemExit(f"Expected one anchor: {old}")
    source = source.replace(old, new, 1)


replace("    fn m13_open(", "    fn m25_open(")
replace("ctx:*mut c_void)->*mut c_void;", """ctx:*mut c_void,defer_fixed_images:i32)->*mut c_void;
    fn m25_next_image(doc:*mut c_void,url:*mut *const c_char)->u64;
    fn m25_finish_image(doc:*mut c_void,ticket:u64,resource:*const Resource)->i32;""")
replace("impl Resources {", """impl Resources {
    fn new(base:Url,trusted:bool)->Self {
        Self { base,trusted,css_bytes:0,scratch:Vec::new(),final_css_url:None,
               preview:0,saw_images:false,css_replay:Vec::new() }
    }
""")
replace("let res=Resources{base:r.final_url.clone(),trusted,css_bytes:0,scratch:Vec::new(),final_css_url:None,preview:0,saw_images:false,css_replay:Vec::new()};",
        "let res=Resources::new(r.final_url.clone(),trusted);")
replace("    dims: (u32,u32),", "    dims: (u32,u32),\n    defer_fixed_images: bool,")
replace("doc:ptr::null_mut(),dims:(0,0)", "doc:ptr::null_mut(),dims:(0,0),defer_fixed_images:false")
replace("struct View {", "struct View {\n    needs_repaint: bool,")
replace("Ok(View{w,h,scroll,doc_height:dh as u32,rgb:Vec::new(),link})",
        "Ok(View{needs_repaint:false,w,h,scroll,doc_height:dh as u32,rgb:Vec::new(),link})")
replace("Ok(View{w,h,scroll,doc_height:dh as u32,rgb,link:None})",
        "Ok(View{needs_repaint:false,w,h,scroll,doc_height:dh as u32,rgb,link:None})")
replace("if reuse{v.scroll as i32}else{-1}", "if reuse && !v.needs_repaint {v.scroll as i32}else{-1}")
replace("m13_open(self.body.as_ptr(),self.body.len(),w as i32,h as i32,base.as_ptr(),resource,ctx)",
        "m25_open(self.body.as_ptr(),self.body.len(),w as i32,h as i32,base.as_ptr(),resource,ctx,self.defer_fixed_images as i32)")
replace("struct App {", """struct App {
    defer_fixed_images: bool,""")
replace("Self{history:History::new(url),", "Self{defer_fixed_images:false,history:History::new(url),")
replace('        let defer=std::env::var_os("M18_DEFER_IMAGES").is_some();',
        '''        page.defer_fixed_images=self.defer_fixed_images;
        let defer=!self.defer_fixed_images && std::env::var_os("M18_DEFER_IMAGES").is_some();''')
replace("fn run_x11(mut app:App)->R<()> {", Path(__file__).with_name("worker.rs").read_text()
        + "\nfn run_x11(mut app:App)->R<()> {")
replace("""    refresh(&mut app,&mut conn,window)?;
    loop {
        let first=conn.wait_event().map_err(err)?;""", """    app.defer_fixed_images=std::env::var_os("M25_VISIBLE_IMAGES").is_some();
    let mut images=ImageWorker::default();
    refresh(&mut app,&mut conn,window)?;
    loop {
        if images.service(&mut app)? {
            app.present(&mut conn,window)?;
        }
        let first=if images.pending.is_some() {
            match conn.wait_event_timeout(std::time::Duration::from_millis(25)).map_err(err)? {
                Some(event)=>event,
                None=>continue,
            }
        }else{
            conn.wait_event().map_err(err)?
        };""")
path.write_text(source)
