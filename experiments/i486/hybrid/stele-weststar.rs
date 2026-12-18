// SPDX-License-Identifier: GPL-3.0-or-later
//! H01 experimental browser shell. Uses Stele's actual library modules.
//! Weststar owns HTML parsing, CSS, layout, document painting and link hits.
//! No second DOM/layout, no SDL. Only trusted local/network documents.
use std::collections::HashMap;
use std::io::{BufRead, BufReader, Read, Write};
use std::path::PathBuf;
use std::process::{Command, Stdio};
use stele::backend::{chrome, raster};
use stele::backend::address_edit::AddressEdit;
use stele::backend::x11::{self as xproto, XIntent, EditIntent};
use stele::browser::History;
use stele::fetch::{self, Request, Url};
use stele::surface::{Color, MemSurface, Rect, Surface};
const X11_LINE_SCROLL: u32 = 60;
const DEFAULT_W: u32 = 640;
const DEFAULT_H: u32 = 480;
const LIMIT: usize = 256*1024;
const SHEET_TOTAL: usize = 512*1024;
type R<T> = Result<T,String>;
fn err(e: impl std::fmt::Display) -> String { e.to_string() }

fn decode_hex(s: &str) -> R<String> {
    if s.len()>4096 || s.len()%2!=0 {return Err("bad worker hex".into());}
    let mut b=Vec::with_capacity(s.len()/2);
    for pair in s.as_bytes().chunks_exact(2) {
        let st=std::str::from_utf8(pair).map_err(err)?;
        b.push(u8::from_str_radix(st,16).map_err(err)?);
    }
    String::from_utf8(b).map_err(err)
}
fn allowed(url: &Url, trusted: bool) -> bool {
    match url.scheme().as_str() {
        "file" | "about" | "data" => true,
        "http" | "https" => trusted,
        _ => false,
    }
}
struct Session {
    final_url: Url,
    body: Vec<u8>,
    css: HashMap<String, Option<Vec<u8>>>,
    css_bytes: usize,
    trusted: bool,
}
struct View {
    w: u32, h: u32, scroll: u32, doc_height: u32, rgb: Vec<u8>, link: Option<String>,
}
impl Session {
    fn load(url: &Url, trusted: bool) -> R<Self> {
        if !allowed(url,trusted) {return Err("network requires --trusted-network (experimental C engine)".into());}
        let response=fetch::fetch(&Request::get(url.clone())).map_err(fetch::err_to_string)?;
        if response.body.len()>LIMIT {return Err("document exceeds 256 KiB experiment limit".into());}
        let body=match String::from_utf8(response.body) {
            Ok(s)=>s.into_bytes(),
            Err(e)=>String::from_utf8_lossy(e.as_bytes()).into_owned().into_bytes(),
        };
        if body.len()>LIMIT {return Err("UTF-8 document exceeds limit".into());}
        eprintln!("H01 FETCH document {} status={} bytes={}",response.final_url.as_str(),response.status,body.len());
        Ok(Self{final_url:response.final_url,body,css:HashMap::new(),css_bytes:0,trusted})
    }
    fn stylesheet(&mut self, href: &str) -> Option<&[u8]> {
        let url=self.final_url.resolve(href);
        let key=url.as_str().to_string();
        if !self.css.contains_key(&key) {
            if self.css.len()>=32 {return None;}
            let remote=matches!(self.final_url.scheme().as_str(),"http"|"https");
            let permitted=allowed(&url,self.trusted)&&!(remote&&url.scheme()=="file")&&url.scheme()!="about";
            let result=if permitted {
                fetch::fetch(&Request::get(url.clone())).ok().and_then(|r|{
                    let css_type=r.header("content-type").map(|v|v.split(';').next().unwrap_or("").trim().eq_ignore_ascii_case("text/css")).unwrap_or(true);
                    if r.status/100!=2||r.body.len()>LIMIT||!css_type {return None;}
                    if self.css_bytes+r.body.len()>SHEET_TOTAL{return None;}
                    Some(r.body)
                })
            } else {None};
            if let Some(ref body)=result {
                self.css_bytes+=body.len();
                eprintln!("H01 FETCH stylesheet {} bytes={}",key,body.len());
            } else {eprintln!("H01 omitted stylesheet {}",key);}
            self.css.insert(key.clone(),result);
        }
        self.css.get(&key).and_then(|v|v.as_deref())
    }
    fn render(&mut self,w:u32,h:u32,scroll:u32,hit:Option<(u32,u32)>) -> R<View> {
        if w==0||w>800||h==0||h>600 {return Err("viewport outside 1..800 x 1..600 experiment".into());}
        let worker=std::env::var_os("STELE_WESTSTAR_WORKER").map(PathBuf::from).unwrap_or_else(||{
            let mut p=std::env::current_exe().unwrap_or_else(|_|PathBuf::from("stele-weststar"));
            p.set_file_name("weststar-worker");p
        });
        let mut cmd=if let Some(q)=std::env::var_os("STELE_WESTSTAR_QEMU") {
            let mut c=Command::new(q);c.args(["-cpu","486"]).arg(&worker);c
        } else {Command::new(&worker)};
        let (hx,hy)=hit.map(|(x,y)|(x as i32,y as i32)).unwrap_or((-1,-1));
        cmd.args([w.to_string(),h.to_string(),scroll.min(20000).to_string(),hx.to_string(),hy.to_string(),self.body.len().to_string()]);
        let mut child=cmd.stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::inherit()).spawn().map_err(err)?;
        let result=(|| -> R<View> {
            let mut input=child.stdin.take().ok_or("worker stdin")?;
            let mut output=BufReader::new(child.stdout.take().ok_or("worker stdout")?);
            input.write_all(&self.body).map_err(err)?;
            input.flush().map_err(err)?;
            for _ in 0..=32 {
                let mut line=String::new();
                let n=(&mut output).take(8192).read_line(&mut line).map_err(err)?;
                if n==0||!line.ends_with('\n'){return Err("worker stopped or returned invalid protocol".into());}
                let mut fields=line.split_whitespace();
                match fields.next() {
                    Some("CSS")=>{
                        let href=decode_hex(fields.next().ok_or("empty CSS request")?)?;
                        if fields.next().is_some(){return Err("invalid CSS request".into());}
                        match self.stylesheet(&href) {
                            Some(b)=>{writeln!(input,"{}",b.len()).map_err(err)?;input.write_all(b).map_err(err)?;}
                            None=>{writeln!(input,"-1").map_err(err)?;}
                        }
                        input.flush().map_err(err)?;
                    },
                    Some("READY")=>{
                        let dh=fields.next().ok_or("missing doc height")?.parse::<u32>().map_err(err)?;
                        let actual=fields.next().ok_or("missing scroll")?.parse::<u32>().map_err(err)?;
                        let l=fields.next().ok_or("missing link")?;
                        if dh<h||dh>20000||actual>dh-h||fields.next().is_some(){return Err("invalid READY".into());}
                        let link=if l=="-"{None}else{Some(decode_hex(l)?)};
                        let mut rgb=if hit.is_some(){Vec::new()}else{vec![0;w as usize*h as usize*3]};
                        output.read_exact(&mut rgb).map_err(err)?;
                        drop(input);
                        // Refuse trailing protocol data.
                        let mut byte=[0u8;1];
                        if output.read(&mut byte).map_err(err)?!=0{return Err("worker emitted trailing bytes".into());}
                        return Ok(View{w,h,scroll:actual,doc_height:dh,rgb,link});
                    },
                    _=>return Err("unrecognized worker response".into()),
                }
            }
            Err("too many worker requests".into())
        })();
        if result.is_err(){let _=child.kill();}
        let status=child.wait().map_err(err)?;
        if !status.success(){return Err(format!("Weststar worker exited {status}: {}",result.err().unwrap_or_default()));}
        result
    }
}
struct App {
    history: History,
    session: Option<Session>,
    view: Option<View>,
    edit: AddressEdit,
    w:u32,h:u32,
    status:String,
    loading:bool,
    trusted:bool,
}
impl App {
    fn new(url:Url,trusted:bool,w:u32,h:u32)->Self {
        Self{history:History::new(url),session:None,view:None,edit:AddressEdit::default(),w,h,status:"Weststar experiment".into(),loading:false,trusted}
    }
    fn viewport(&self)->Rect{chrome::layout(self.w,self.h).viewport}
    fn load(&mut self)->R<()> {
        self.view=None;
        self.session=None;
        let page=Session::load(self.history.current(),self.trusted)?;
        self.session=Some(page);self.reflow(0)
    }
    fn reflow(&mut self,scroll:u32)->R<()> {
        let vp=self.viewport();
        let s=self.session.as_mut().ok_or("no document")?;
        let view=s.render(vp.w,vp.h,scroll,None)?;
        self.status=format!("Weststar | y={} / {}",view.scroll,view.doc_height);
        self.view=Some(view);Ok(())
    }
    fn hit(&mut self,x:u32,y:u32)->R<Option<Url>> {
        let vp=self.viewport();
        let scroll=self.view.as_ref().map(|v|v.scroll).unwrap_or(0);
        let session=self.session.as_mut().ok_or("no document")?;
        let view=session.render(vp.w,vp.h,scroll,Some((x,y)))?;
        if let Some(href)=view.link {
            eprintln!("H01 HIT {}",href);
            if href.starts_with('#'){return Err("fragment navigation pending".into());}
            let url=session.final_url.resolve(&href);
            if matches!(session.final_url.scheme().as_str(),"http"|"https")&&url.scheme()=="file" {
                return Err("remote-to-file navigation refused".into());
            }
            if !allowed(&url,self.trusted){return Err("navigation refused".into());}
            Ok(Some(url))
        }else{Ok(None)}
    }
    fn compose(&self)->MemSurface {
        let lay=chrome::layout(self.w,self.h);
        let mut surface=MemSurface::new(self.w,self.h,Color::WHITE);
        if let Some(v)=&self.view{
            for y in 0..v.h.min(lay.viewport.h) {
                for x in 0..v.w.min(lay.viewport.w) {
                    let i=((y*v.w+x)*3) as usize;
                    surface.put_pixel(lay.viewport.x+x as i32,lay.viewport.y+y as i32,Color::rgb(v.rgb[i],v.rgb[i+1],v.rgb[i+2]));
                }
            }
        }
        let edit=if self.edit.focused{Some((self.edit.buffer.as_str(),self.edit.cursor))}else{None};
        let url=self.session.as_ref().map(|s|s.final_url.as_str()).unwrap_or(self.history.current().as_str());
        let cs=chrome::ChromeState{url,edit,status:&self.status,loading:self.loading,throbber_frame:0,can_go_back:self.history.can_go_back(),can_go_forward:self.history.can_go_forward()};
        chrome::draw(&mut surface,&lay,&cs);surface
    }
    fn present(&self,conn:&mut protolith::x11::Connection,window:protolith::x11::WindowId)->R<()> {
        let surface=self.compose();
        let frame=protolith::Frame::rgba8(surface.bytes(),self.w,self.h).map_err(err)?;
        conn.present(window,&frame).map_err(err)
    }
}
fn refresh(app:&mut App,conn:&mut protolith::x11::Connection,window:protolith::x11::WindowId)->R<()> {
    app.loading=true;app.status="Loading via Stele...".into();
    app.present(conn,window)?;
    if let Err(e)=app.load(){app.status=format!("Failed: {e}");eprintln!("{}",app.status);}
    app.loading=false;app.present(conn,window)
}
fn run_x11(mut app:App)->R<()> {
    use protolith::x11::{Connection,WindowOptions};
    let mut conn=Connection::open().map_err(err)?;
    let window=conn.create_window(WindowOptions::new(app.w,app.h).title("Stele / Weststar H01").class("stele-weststar","SteleWeststar")).map_err(err)?;
    refresh(&mut app,&mut conn,window)?;
    loop {
        let first=conn.wait_event().map_err(err)?;
        let mut batch=vec![first];
        while let Some(ev)=conn.poll_event().map_err(err)? {batch.push(ev);}
        let intents=batch.iter().filter_map(|ev|classify_x11_intent(ev,app.h,app.edit.focused)).collect();
        for intent in xproto::coalesce(intents) {
            let mut reload=false;
            match intent {
                XIntent::Quit=>return Ok(()),
                XIntent::Expose{..}=>continue,
                XIntent::Resize{w,h}=>{
                    if w>800||h>600||w==0||h<64{eprintln!("H01 resize outside supported 800x600");continue;}
                    if (app.w,app.h)==(w as u32,h as u32){continue;}
                    app.w=w as u32;app.h=h as u32;
                    let scroll=app.view.as_ref().map(|v|v.scroll).unwrap_or(0);
                    if let Err(e)=app.reflow(scroll){app.view=None;app.status=e;}
                },
                XIntent::ScrollBy(d)=>{
                    if let Some(v)=&app.view{
                        let y=(v.scroll as i64+d as i64).clamp(0,(v.doc_height-v.h) as i64) as u32;
                        if y!=v.scroll{if let Err(e)=app.reflow(y){app.status=e;}}
                    }
                },
                XIntent::Reload=>reload=true,
                XIntent::Click{x,y}=>{
                    let lay=chrome::layout(app.w,app.h);
                    if app.edit.focused&&!x11_point_in_rect(lay.address,x,y){app.edit.blur();}
                    if x11_point_in_rect(lay.back,x,y){reload=app.history.back();}
                    else if x11_point_in_rect(lay.forward,x,y){reload=app.history.forward();}
                    else if x11_point_in_rect(lay.reload,x,y){reload=true;}
                    else if x11_point_in_rect(lay.address,x,y){
                        if !app.edit.focused{app.edit.focus(app.history.current().as_str());}
                    }else if x11_point_in_rect(lay.attest,x,y){
                        app.status="Experimental renderer; not a Stele attestation".into();
                    }else if x11_point_in_rect(lay.viewport,x,y)&&app.view.is_some(){
                        match app.hit((x as i32-lay.viewport.x) as u32,(y as i32-lay.viewport.y) as u32){
                            Ok(Some(url))=>{app.history.navigate(url);reload=true;}
                            Ok(None)=>{},Err(e)=>app.status=e,
                        }
                    }
                },
                XIntent::Edit(op)=>match op {
                    EditIntent::Insert(c)=>app.edit.insert_char(c),
                    EditIntent::Backspace=>app.edit.backspace(),
                    EditIntent::Delete=>app.edit.delete_forward(),
                    EditIntent::Left=>app.edit.move_left(),
                    EditIntent::Right=>app.edit.move_right(),
                    EditIntent::Home=>app.edit.move_home(),
                    EditIntent::End=>app.edit.move_end(),
                    EditIntent::Cancel=>app.edit.blur(),
                    EditIntent::Commit=>{if let Some(raw)=app.edit.commit(){app.history.navigate(resolve_url(&normalize_address_input(&raw)));reload=true;}},
                }
            }
            if reload{refresh(&mut app,&mut conn,window)?;}else{app.present(&mut conn,window)?;}
        }
    }
}
fn run()->R<()> {
    let mut args:Vec<String>=std::env::args().skip(1).collect();
    let trusted=args.iter().any(|a|a=="--trusted-network");
    args.retain(|a|a!="--trusted-network");
    if args.is_empty()||args[0]=="--help" {
        println!("stele-weststar [--trusted-network] URL\nstele-weststar [--trusted-network] --capture URL OUT.png [scroll]\nstele-weststar [--trusted-network] --hit URL X Y [scroll]\nstele-weststar [--trusted-network] --render-fb URL\nTrusted documents only; no JS, no image decoder in H01.");
        return Ok(());
    }
    let mode=args[0].clone();
    if mode=="--capture"||mode=="--hit"||mode=="--render-fb" {
        if args.len()<2{return Err("missing URL".into());}
        let (w,h)=if mode=="--render-fb"{
            let info=protolith::fbdev::read_fb_info(std::path::Path::new("/sys/class/graphics/fb0")).map_err(err)?;
            (info.width,info.height)
        }else{(DEFAULT_W,DEFAULT_H)};
        if w>800||h>600||w==0||h<64{return Err("display exceeds 800x600 experiment".into());}
        let mut app=App::new(resolve_url(&args[1]),trusted,w,h);
        app.load()?;
        if mode=="--capture" {
            let output=args.get(2).ok_or("missing output PNG")?;
            if let Some(y)=args.get(3){app.reflow(y.parse().map_err(err)?)?;}
            std::fs::write(output,raster::encode_png(&app.compose())).map_err(err)?;
            println!("H01 CAPTURE {}",output);
        }else if mode=="--hit" {
            let x=args.get(2).ok_or("missing x")?.parse().map_err(err)?;
            let y=args.get(3).ok_or("missing y")?.parse().map_err(err)?;
            if let Some(s)=args.get(4){app.reflow(s.parse().map_err(err)?)?;}
            println!("H01 LINK {:?}",app.hit(x,y)?.map(|u|u.as_str().to_string()));
        }else{
            let surface=app.compose();let frame=protolith::Frame::rgba8(surface.bytes(),w,h).map_err(err)?;
            let mut fb=protolith::fbdev::Framebuffer::open_paths(std::path::Path::new("/sys/class/graphics/fb0"),std::path::Path::new("/dev/fb0")).map_err(err)?;
            fb.present(&frame).map_err(err)?;
        }
        Ok(())
    }else{
        let source=if mode=="--x11"{args.get(1).ok_or("missing URL")?}else{&args[0]};
        run_x11(App::new(resolve_url(source),trusted,DEFAULT_W,DEFAULT_H))
    }
}
fn main(){if let Err(e)=run(){eprintln!("H01: {e}");std::process::exit(1);}}

// Copied verbatim from pinned Stele src/main.rs: shared URL and input semantics.
fn resolve_url(raw: &str) -> Url {
    let scheme = Url::new(raw).scheme();
    // `about` passes through unresolved, same as `http`/`file` --
    // packet/attestation-modal: without this, every CLI entry point
    // (`--dump-text`, `--dump-png`, `--render-fb`, `--x11`) falls through to
    // the filesystem-path branch below and mangles `about:attestations`
    // into a bogus `file://<cwd>/about:attestations`, making the scheme
    // handler (`fetch::about`) unreachable from the CLI (design doc's
    // "Current state" finding, packet/attestation-modal).
    if scheme == "http" || scheme == "https" || scheme == "file" || scheme == "about" {
        return Url::new(raw);
    }
    let path = std::path::Path::new(raw);
    let abs = if path.is_absolute() {
        path.to_path_buf()
    } else {
        std::env::current_dir().map(|cwd| cwd.join(path)).unwrap_or_else(|_| path.to_path_buf())
    };
    Url::new(format!("file://{}", abs.display()))
}

fn normalize_address_input(raw: &str) -> String {
    let s = raw.trim();
    if s.is_empty()
        || s.contains("://")
        || s.starts_with("about:")
        || s.starts_with("data:")
        || s.starts_with('/')
        || s.starts_with("./")
        || s.starts_with("../")
        || s.starts_with('~')
    {
        return s.to_string();
    }
    format!("http://{s}")
}

fn classify_x11_intent(ev: &protolith::x11::Event, height: u32, address_focused: bool) -> Option<stele::backend::x11::XIntent> {
    use protolith::x11::{Event, Key, MouseButton};
    use stele::backend::x11::{EditIntent, XIntent};
    match ev {
        Event::Scroll { dy, .. } if !address_focused && *dy != 0 => Some(XIntent::ScrollBy(dy.saturating_mul(X11_LINE_SCROLL as i32))),
        Event::Scroll { .. } => None, // focused, or horizontal-only (dy == 0)
        Event::Button { button: MouseButton::Left, pressed: true, x, y, .. } => {
            Some(XIntent::Click { x: (*x).clamp(i16::MIN as i32, i16::MAX as i32) as i16, y: (*y).clamp(i16::MIN as i32, i16::MAX as i32) as i16 })
        }
        Event::Button { .. } => None,
        Event::Resized { width, height: eh, .. } => {
            if *width == 0 || *eh == 0 {
                None
            } else {
                Some(XIntent::Resize { w: (*width).min(u16::MAX as u32) as u16, h: (*eh).min(u16::MAX as u32) as u16 })
            }
        }
        Event::CloseRequested { .. } => Some(XIntent::Quit),
        Event::Key { key, modifiers, pressed: true, .. } => {
            // Ctrl+Q: a modifier quit that works regardless of address-bar
            // focus (see doc comment above) -- checked before the
            // `address_focused` split so it can never be swallowed/routed
            // to `Edit(Insert('q'))` like a bare `q` is while focused.
            // Caps Lock is ignored (as before R07): protolith delivers `Q`
            // with Caps Lock on, which still counts as `q`; Shift+q does not.
            let is_q = match key {
                Key::Character('q') => true,
                Key::Character('Q') => modifiers.caps_lock && !modifiers.shift,
                _ => false,
            };
            if modifiers.ctrl && is_q {
                return Some(XIntent::Quit);
            }

            if address_focused {
                return match key {
                    Key::Character(c) => Some(XIntent::Edit(EditIntent::Insert(*c))),
                    Key::Backspace => Some(XIntent::Edit(EditIntent::Backspace)),
                    Key::Delete => Some(XIntent::Edit(EditIntent::Delete)),
                    Key::Left => Some(XIntent::Edit(EditIntent::Left)),
                    Key::Right => Some(XIntent::Edit(EditIntent::Right)),
                    Key::Home => Some(XIntent::Edit(EditIntent::Home)),
                    Key::End => Some(XIntent::Edit(EditIntent::End)),
                    Key::Enter => Some(XIntent::Edit(EditIntent::Commit)),
                    Key::Escape => Some(XIntent::Edit(EditIntent::Cancel)),
                    // Global shortcuts (scroll/reload), Tab and every other
                    // key are swallowed while typing -- see doc comment above.
                    _ => None,
                };
            }

            match key {
                Key::Escape => Some(XIntent::Quit),
                _ if is_q => Some(XIntent::Quit),
                Key::Up => Some(XIntent::ScrollBy(-(X11_LINE_SCROLL as i32))),
                Key::Down => Some(XIntent::ScrollBy(X11_LINE_SCROLL as i32)),
                Key::PageUp => Some(XIntent::ScrollBy(-(height as i32))),
                Key::PageDown => Some(XIntent::ScrollBy(height as i32)),
                Key::F(5) => Some(XIntent::Reload),
                _ => None,
            }
        }
        _ => None,
    }
}

fn x11_point_in_rect(rect: Rect, x: i16, y: i16) -> bool {
    let (x, y) = (x as i32, y as i32);
    x >= rect.x && x < rect.x + rect.w as i32 && y >= rect.y && y < rect.y + rect.h as i32
}
