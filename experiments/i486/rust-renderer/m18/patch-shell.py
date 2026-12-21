from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
def rep(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a))
 s=s.replace(a,b)
rep('    fn m13_hit(doc:', '''    fn m18_paint(doc:*mut c_void,scroll:i32,previous:i32,rgb:*mut u8,len:usize,rows:*mut i32,band:unsafe extern "C" fn(*mut c_void,*const u8,usize,i32,i32)->i32,ctx:*mut c_void)->i32;
    fn m13_hit(doc:''')
rep('    final_css_url: Option<CString>,','''    final_css_url: Option<CString>,
    preview: u8, // 0 ordinary, 1 text preview, 2 replay cached CSS
    saw_images: bool,
    css_replay: Vec<(String,Option<(Vec<u8>,CString)>)>,
''')
rep('        let r=fetch::fetch(&Request::get(url)).ok()?;', '''        if kind==2&&self.preview==1 {
            self.saw_images=true;
            return None;
        }
        if kind==1 {
            let key=url.as_str().to_string();
            if self.preview==2 {
                if !self.css_replay.is_empty()&&self.css_replay[0].0==key {
                    let (_,entry)=self.css_replay.remove(0);
                    let (bytes,final_url)=entry?;
                    self.css_bytes+=bytes.len();
                    self.scratch=bytes;
                    self.final_css_url=Some(final_url);
                    return Some((0,0));
                }
                // An unexpected traversal must never use a different sheet.
                self.css_replay.clear();
            }
            let result=self.get_css(url,remote);
            if self.preview==1 {
                let entry=if result.is_some(){Some((self.scratch.clone(),self.final_css_url.as_ref().unwrap().clone()))}else{None};
                self.css_replay.push((key,entry));
            }
            return result;
        }
        let r=fetch::fetch(&Request::get(url)).ok()?;''')
start=s.index('        if kind==1 {\n            let css_type=')
end=s.index('        if kind!=2',start)
css=s[start:end]
s=s[:start]+s[end:]
rep('        Some((im.width,im.height))\n    }','''        Some((im.width,im.height))
    }
    fn get_css(&mut self,url:Url,remote:bool)->Option<(u32,u32)> {
        let r=fetch::fetch(&Request::get(url)).ok()?;
        if r.status/100!=2{return None;}
'''+css.split('        if kind==1 {\n',1)[1].rsplit('        }',1)[0].replace('return Some((0,0));','Some((0,0))')+'''    }''')
rep('} else {eprintln!("M13 OMIT kind={kind} href={href}");0}', '} else {if !(kind==2&&res.preview==1){eprintln!("M13 OMIT kind={kind} href={href}");}0}')
rep('final_css_url:None};','final_css_url:None,preview:0,saw_images:false,css_replay:Vec::new()};')
rep('impl Session {','''// The C callback is synchronous. It borrows the completed RGB rows only
// until it returns; it never calls any C document operation.
type BandSink<'a> = dyn FnMut(&[u8],u32,u32)->R<()>+'a;
struct BandProgress<'a> {sink:&'a mut BandSink<'a>,width:u32,error:Option<String>}
unsafe extern "C" fn band_ready(ctx:*mut c_void,rgb:*const u8,len:usize,top:i32,rows:i32)->i32 {
    let progress=&mut *(ctx as *mut BandProgress<'_>);
    let stride=progress.width as usize*3;
    let start=top as usize*stride;
    let end=(top+rows) as usize*stride;
    let bytes=std::slice::from_raw_parts(rgb,len);
    // A uniform fill is not the first document content. The legacy
    // compositor can produce RGB(254,254,254) for a white background, so
    // testing against literal 255 would present a blank band.
    let band=&bytes[start..end];
    if !band.chunks_exact(3).any(|pixel|pixel!=&band[..3]){return 1;}
    progress.error=(progress.sink)(bytes,progress.width,(top+rows) as u32).err();
    0
}
impl Session {''')
rep('mut previous:Option<View>)->R<View>{\n        if w==0','''previous:Option<View>)->R<View>{
        self.render_with(w,h,scroll,hit,previous,None)
    }
    fn render_with<'a>(&mut self,w:u32,h:u32,scroll:u32,hit:Option<(u32,u32)>,mut previous:Option<View>,sink:Option<&'a mut BandSink<'a>>)->R<View>{
        if w==0''')
rep('_=>(-1,vec![0u8;(w*h*3) as usize]),','_=>(-1,vec![if sink.is_some(){255u8}else{0u8};(w*h*3) as usize]),')
rep('        let actual=unsafe{m13_paint(self.doc,scroll as i32,prior,rgb.as_mut_ptr(),rgb.len(),&mut rows)};', '''        let actual=if let Some(sink)=sink {
            let mut progress=BandProgress{sink,width:w,error:None};
            let result=unsafe{m18_paint(self.doc,scroll as i32,prior,rgb.as_mut_ptr(),rgb.len(),&mut rows,band_ready,(&mut progress as *mut BandProgress<'_>).cast())};
            if let Some(e)=progress.error{return Err(e);}
            result
        }else{unsafe{m13_paint(self.doc,scroll as i32,prior,rgb.as_mut_ptr(),rgb.len(),&mut rows)}};''')
# Refactor the compositor to share the actual chrome and pixel path with previews.
rep('''        let lay=chrome::layout(self.w,self.h);
        let mut surface=MemSurface::new(self.w,self.h,Color::WHITE);
        if let Some(v)=&self.view{
            for y in 0..v.h.min(lay.viewport.h) {
                for x in 0..v.w.min(lay.viewport.w) {
                    let i=((y*v.w+x)*3) as usize;
                    surface.put_pixel(lay.viewport.x+x as i32,lay.viewport.y+y as i32,Color::rgb(v.rgb[i],v.rgb[i+1],v.rgb[i+2]));
                }
            }
        }''','''        let url=self.session.as_ref().map(|s|s.final_url.as_str()).unwrap_or(self.history.current().as_str());
        self.compose_rgb(url,self.view.as_ref().map(|v|(v.rgb.as_slice(),v.w,v.h)))
    }
    fn compose_rgb(&self,url:&str,pixels:Option<(&[u8],u32,u32)>)->MemSurface {
        let lay=chrome::layout(self.w,self.h);
        let mut surface=MemSurface::new(self.w,self.h,Color::WHITE);
        if let Some((rgb,w,rows))=pixels{
            for y in 0..rows.min(lay.viewport.h) {
                for x in 0..w.min(lay.viewport.w) {
                    let i=((y*w+x)*3) as usize;
                    surface.put_pixel(lay.viewport.x+x as i32,lay.viewport.y+y as i32,Color::rgb(rgb[i],rgb[i+1],rgb[i+2]));
                }
            }
        }''')
rep('''        let url=self.session.as_ref().map(|s|s.final_url.as_str()).unwrap_or(self.history.current().as_str());
        let cs=''','''        let cs=''')
rep('    fn reflow(&mut self,scroll:u32)->R<()> {','''    // The live X11 and framebuffer paths use exactly this method. No event
    // dispatch occurs with a provisional/half-painted document.
    fn load_progress(&mut self,publish:&mut dyn FnMut(&MemSurface)->R<()>)->R<()> {
        let t=std::time::Instant::now();
        self.view=None;self.session=None;
        let mut page=Session::load(self.history.current(),self.trusted)?;
        let vp=self.viewport();
        let url=page.final_url.as_str().to_string();
        let defer=std::env::var_os("M18_DEFER_IMAGES").is_some();
        if defer{page.resources.preview=1;}
        let mut view={
            let mut sink=|rgb:&[u8],w:u32,rows:u32|->R<()> {
                publish(&self.compose_rgb(&url,Some((rgb,w,rows))))?;
                eprintln!("M18 FIRST_PRESENT_US {} rows={rows}",t.elapsed().as_micros());
                Ok(())
            };
            page.render_with(vp.w,vp.h,0,None,None,Some(&mut sink))?
        };
        if defer&&page.resources.saw_images {
            // Paint the complete text preview before issuing any image GET;
            // only one C tree and one RGB viewport survive at a time.
            publish(&self.compose_rgb(&url,Some((&view.rgb,view.w,view.h))))?;
            eprintln!("M18 PREVIEW_PRESENT_US {}",t.elapsed().as_micros());
            drop(view);
            page.close();
            page.resources.preview=2;
            view=page.render(vp.w,vp.h,0,None,None)?;
        }
        page.resources.preview=0;
        page.resources.css_replay=Vec::new();
        self.status=format!("Weststar | y={} / {}",view.scroll,view.doc_height);
        self.view=Some(view);self.session=Some(page);
        self.loading=false;
        publish(&self.compose())?;
        eprintln!("M18 FINAL_PRESENT_US {}",t.elapsed().as_micros());
        Ok(())
    }
    fn reflow(&mut self,scroll:u32)->R<()> {''')
rep('''    if let Err(e)=app.load(){app.status=format!("Failed: {e}");eprintln!("{}",app.status);}
    app.loading=false;app.present(conn,window)''','''    let (w,h)=(app.w,app.h);
    let mut publish=|surface:&MemSurface|->R<()> {
        let frame=protolith::Frame::rgba8(surface.bytes(),w,h).map_err(err)?;
        conn.present(window,&frame).map_err(err)
    };
    if let Err(e)=app.load_progress(&mut publish){
        app.status=format!("Failed: {e}");eprintln!("{}",app.status);
        app.loading=false;app.present(conn,window)?;
    }
    Ok(())''')
rep('''        app.load()?;
        if mode=="--capture"''','''        if mode!="--render-fb"{app.load()?;}
        if mode=="--capture"''')
rep('''            let surface=app.compose();let frame=protolith::Frame::rgba8(surface.bytes(),w,h).map_err(err)?;
            let mut fb=protolith::fbdev::Framebuffer::open_paths(std::path::Path::new("/sys/class/graphics/fb0"),std::path::Path::new("/dev/fb0")).map_err(err)?;
            fb.present(&frame).map_err(err)?;''','''            let mut fb=protolith::fbdev::Framebuffer::open_paths(std::path::Path::new("/sys/class/graphics/fb0"),std::path::Path::new("/dev/fb0")).map_err(err)?;
            app.loading=true;
            app.load_progress(&mut |surface:&MemSurface|{
                let frame=protolith::Frame::rgba8(surface.bytes(),w,h).map_err(err)?;
                fb.present(&frame).map_err(err)
            })?;''')
# Capture the same live presentation function into a test sink, avoiding a
# separate simulation of the progressive loading path.
rep('    if mode=="--m13-replay" ||', '''    if mode=="--m18-progress" {
        if args.len()!=3{return Err("usage --m18-progress OUTDIR URL".into());}
        let dir=std::path::Path::new(&args[1]);std::fs::create_dir_all(dir).map_err(err)?;
        let mut app=App::new(resolve_url(&args[2]),trusted,DEFAULT_W,DEFAULT_H);
        app.loading=true;
        let mut count=0;
        return app.load_progress(&mut |surface:&MemSurface|{
            // Raw RGBA avoids charging first-paint time for PNG encoding.
            std::fs::write(dir.join(format!("{count}.rgba")),surface.bytes()).map_err(err)?;
            count+=1;Ok(())
        });
    }
    if mode=="--m13-replay" ||''')
p.write_text(s)
