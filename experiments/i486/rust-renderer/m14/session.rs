// SPDX-License-Identifier: GPL-3.0-or-later
// Inserted into the pinned H01 browser shell; replaces the subprocess protocol.
use std::ffi::{c_char, c_void, CStr, CString};
use std::ptr;
const DOC_LIMIT: usize = 1024*1024;
const ASSET_LIMIT: usize = 2*1024*1024;
const CSS_LIMIT: usize = 512*1024;
#[repr(C)]
struct Resource { data: *const u8, len: usize, width: u32, height: u32, final_url: *const c_char }
extern "C" {
    fn m13_open(html:*const u8,len:usize,w:i32,h:i32,base:*const c_char,fetch:unsafe extern "C" fn(*mut c_void,u32,*const c_char,*mut Resource)->i32,ctx:*mut c_void)->*mut c_void;
    fn m13_height(doc:*const c_void)->i32;
    fn m13_paint(doc:*mut c_void,scroll:i32,previous:i32,rgb:*mut u8,len:usize,rows:*mut i32)->i32;
    fn m13_hit(doc:*mut c_void,scroll:i32,x:i32,y:i32,out:*mut c_char,cap:usize)->i32;
    fn m13_close(doc:*mut c_void);
}
struct Resources {
    base: Url,
    trusted: bool,
    css_bytes: usize,
    scratch: Vec<u8>,
    final_css_url: Option<CString>,
}
impl Resources {
    fn get(&mut self, kind:u32, href:&str)->Option<(u32,u32)> {
        self.scratch=Vec::new();
        self.final_css_url=None;
        let url=self.base.resolve(href);
        let remote=matches!(self.base.scheme().as_str(),"http"|"https");
        if !allowed(&url,self.trusted)||(remote&&url.scheme()=="file")||url.scheme()=="about" {return None;}
        let r=fetch::fetch(&Request::get(url)).ok()?;
        if r.status/100!=2{return None;}
        if kind==1 {
            let css_type=r.header("content-type").map(|v|v.split(';').next().unwrap_or("").trim().eq_ignore_ascii_case("text/css")).unwrap_or(true);
            if r.body.len()>CSS_LIMIT||self.css_bytes+r.body.len()>CSS_LIMIT||!css_type{return None;}
            if !allowed(&r.final_url,self.trusted)||(remote&&r.final_url.scheme()=="file"){return None;}
            self.final_css_url=Some(CString::new(r.final_url.as_str()).ok()?);
            self.css_bytes+=r.body.len();
            self.scratch=r.body;
            eprintln!("M13 CSS {} {}",r.final_url.as_str(),self.scratch.len());
            return Some((0,0));
        }
        if kind!=2||r.body.len()>ASSET_LIMIT{return None;}
        // The copied Stele decoder has a one-megapixel cap and GIF first-frame
        // mode for this experiment. Never trust host-decoded BGRA input.
        let frames=stele::img::decode_bytes(&r.body,r.header("content-type")).ok()?;
        let mut im=frames.into_iter().next()?.image;
        let n=(im.width as usize).checked_mul(im.height as usize)?.checked_mul(4)?;
        if n!=im.pixels.len()||n>4*1024*1024{return None;}
        // Weststar's texture is premultiplied BGRA, not Stele's straight RGBA.
        for p in im.pixels.chunks_exact_mut(4) {
            let a=p[3] as u16;
            let pre=|v:u8|->u8 {((v as u16*a+127)/255) as u8};
            let (red,blue)=(pre(p[0]),pre(p[2]));
            p[0]=blue;p[1]=pre(p[1]);p[2]=red;
        }
        self.scratch=im.pixels;
        eprintln!("M13 IMAGE {} {}x{} {}",r.final_url.as_str(),im.width,im.height,n);
        Some((im.width,im.height))
    }
}
// SAFETY: C invokes synchronously, never retains Rust memory beyond the next
// callback, and passes the Box's stable address and a valid C string/output.
unsafe extern "C" fn resource(ctx:*mut c_void,kind:u32,href:*const c_char,out:*mut Resource)->i32 {
    if ctx.is_null()||href.is_null()||out.is_null(){return 0;}
    let Ok(href)=CStr::from_ptr(href).to_str() else{return 0;};
    let res=&mut *(ctx as *mut Resources);
    if let Some((width,height))=res.get(kind,href) {
        *out=Resource{data:res.scratch.as_ptr(),len:res.scratch.len(),width,height,final_url:res.final_css_url.as_ref().map_or(ptr::null(),|s|s.as_ptr())};
        1
    } else {eprintln!("M13 OMIT kind={kind} href={href}");0}
}
struct Session {
    final_url: Url,
    body: Vec<u8>,
    resources: Box<Resources>,
    doc: *mut c_void,
    dims: (u32,u32),
}
struct View {
    w:u32,h:u32,scroll:u32,doc_height:u32,rgb:Vec<u8>,link:Option<String>,
}
impl Session {
    fn load(url:&Url,trusted:bool)->R<Self>{
        if !allowed(url,trusted){return Err("network requires --trusted-network (experimental C engine)".into());}
        let r=fetch::fetch(&Request::get(url.clone())).map_err(fetch::err_to_string)?;
        if r.status/100!=2||r.body.len()>DOC_LIMIT{return Err(format!("document rejected: status={} bytes={}",r.status,r.body.len()));}
        let body=match String::from_utf8(r.body){Ok(s)=>s.into_bytes(),Err(e)=>String::from_utf8_lossy(e.as_bytes()).into_owned().into_bytes()};
        if body.len()>DOC_LIMIT{return Err("UTF-8 document exceeds limit".into());}
        eprintln!("M13 DOCUMENT {} bytes={}",r.final_url.as_str(),body.len());
        let res=Resources{base:r.final_url.clone(),trusted,css_bytes:0,scratch:Vec::new(),final_css_url:None};
        Ok(Self{final_url:r.final_url,body,resources:Box::new(res),doc:ptr::null_mut(),dims:(0,0)})
    }
    fn close(&mut self) {
        if !self.doc.is_null(){unsafe{m13_close(self.doc)};self.doc=ptr::null_mut();}
    }
    fn render(&mut self,w:u32,h:u32,scroll:u32,hit:Option<(u32,u32)>,mut previous:Option<View>)->R<View>{
        if w==0||w>800||h==0||h>600{return Err("viewport outside 1..800 x 1..600".into());}
        if self.doc.is_null()||self.dims!=(w,h){
            self.close();
            previous=None;
            self.resources.css_bytes=0;
            let base=CString::new(self.final_url.as_str()).map_err(err)?;
            let t=std::time::Instant::now();
            let ctx=(&mut *self.resources) as *mut Resources as *mut c_void;
            self.doc=unsafe{m13_open(self.body.as_ptr(),self.body.len(),w as i32,h as i32,base.as_ptr(),resource,ctx)};
            self.resources.scratch=Vec::new();
            if self.doc.is_null(){return Err("Weststar C ABI open failed".into());}
            self.dims=(w,h);
            eprintln!("M13 OPEN {w}x{h}");
            eprintln!("M14 OPEN_US {}",t.elapsed().as_micros());
        }
        let dh=unsafe{m13_height(self.doc)};
        if dh<h as i32||dh>20000{return Err("invalid document height".into());}
        let scroll=scroll.min((dh-h as i32) as u32);
        if let Some((x,y))=hit{
            let mut link=[0u8;2049];
            let n=unsafe{m13_hit(self.doc,scroll as i32,x as i32,y as i32,link.as_mut_ptr().cast(),link.len())};
            if n<0||n as usize>=link.len(){return Err("hit failed".into());}
            let link=if n>0{Some(String::from_utf8(link[..n as usize].to_vec()).map_err(err)?)}else{None};
            return Ok(View{w,h,scroll,doc_height:dh as u32,rgb:Vec::new(),link});
        }
        let reuse=std::env::var_os("M14_FULL_REDRAW").is_none();
        let (prior,mut rgb)=match previous {
            Some(v) if v.w==w&&v.h==h&&v.rgb.len()==(w*h*3) as usize => (if reuse{v.scroll as i32}else{-1},v.rgb),
            _=>(-1,vec![0u8;(w*h*3) as usize]),
        };
        let mut rows=0i32;
        let t=std::time::Instant::now();
        let actual=unsafe{m13_paint(self.doc,scroll as i32,prior,rgb.as_mut_ptr(),rgb.len(),&mut rows)};
        eprintln!("M14 SCROLL y={scroll} rows={rows} us={}",t.elapsed().as_micros());
        if actual<0||actual as u32!=scroll{return Err("paint failed".into());}
        eprintln!("M13 PAINT scroll={scroll}");
        Ok(View{w,h,scroll,doc_height:dh as u32,rgb,link:None})
    }
}
impl Drop for Session {fn drop(&mut self){self.close();}}
