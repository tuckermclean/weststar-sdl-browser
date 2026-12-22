from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
def rep(a,b):
 global s
 assert s.count(a)==1,(s.count(a),a)
 s=s.replace(a,b)
rep('    fn m13_height(doc:', '    fn m19_fragment(doc:*mut c_void,id:*const c_char)->i32;\n    fn m13_height(doc:')
rep('const CSS_LIMIT: usize = 512*1024;', '''const CSS_LIMIT: usize = 512*1024;
fn css_budget()->usize {
    // Experiment only. No unconditional memory increase on 486.
    std::env::var("M19_CSS_BUDGET_KIB").ok().and_then(|s|s.parse::<usize>().ok())
        .map(|k|k.clamp(512,2048)*1024).unwrap_or(CSS_LIMIT)
}
fn without_fragment(s:&str)->&str{s.split_once('#').map_or(s,|(x,_)|x)}
fn fragment(s:&str)->Option<&str>{s.split_once('#').map(|(_,f)|f)}
fn decode_fragment(s:&str)->String{
    let mut v=Vec::with_capacity(s.len());let bytes=s.as_bytes();let mut i=0;
    while i<bytes.len(){
        if bytes[i]==b'%'&&i+2<bytes.len(){
            let hex=|c:u8|->Option<u8>{match c{b'0'..=b'9'=>Some(c-b'0'),b'a'..=b'f'=>Some(c-b'a'+10),b'A'..=b'F'=>Some(c-b'A'+10),_=>None}};
            if let (Some(a),Some(b))=(hex(bytes[i+1]),hex(bytes[i+2])){v.push(a*16+b);i+=3;continue;}
        }
        v.push(bytes[i]);i+=1;
    }
    String::from_utf8_lossy(&v).into_owned()
}''')
rep('''        let r=fetch::fetch(&Request::get(url)).ok()?;
        if r.status/100!=2{return None;}
            let css_type''','''        let name=url.as_str().to_string();
        let r=match fetch::fetch(&Request::get(url)){Ok(r)=>r,Err(e)=>{eprintln!("M19 CSS REJECT fetch {} {}",name,fetch::err_to_string(e));return None;}};
        if r.status/100!=2{eprintln!("M19 CSS REJECT status={} {}",r.status,name);return None;}
            let css_type''')
rep('            if r.body.len()>CSS_LIMIT||self.css_bytes+r.body.len()>CSS_LIMIT||!css_type{return None;}', '''            let budget=css_budget();
            if !css_type{eprintln!("M19 CSS REJECT mime={:?} {}",r.header("content-type"),name);return None;}
            if let Some(enc)=r.header("content-encoding"){if !enc.eq_ignore_ascii_case("identity"){eprintln!("M19 CSS REJECT encoding={} {}",enc,name);return None;}}
            if r.body.len()>budget||self.css_bytes+r.body.len()>budget{eprintln!("M19 CSS REJECT budget bytes={} used={} max={} {}",r.body.len(),self.css_bytes,budget,name);return None;}''')
rep('            eprintln!("M13 CSS {} {}",r.final_url.as_str(),self.scratch.len());','            eprintln!("M13 CSS {} {}",r.final_url.as_str(),self.scratch.len());\n            eprintln!("M19 CSS ACCEPT cumulative={} budget={}",self.css_bytes,budget);')
rep('        let r=fetch::fetch(&Request::get(url.clone())).map_err(fetch::err_to_string)?;', '        let r=fetch::fetch(&Request::get(Url::new(without_fragment(url.as_str())))).map_err(fetch::err_to_string)?;')
rep('    fn close(&mut self) {','''    fn fragment_scroll(&self,fragment:&str)->R<u32>{
        let id=CString::new(decode_fragment(fragment)).map_err(err)?;
        let y=unsafe{m19_fragment(self.doc,id.as_ptr())};
        if y<0{return Err(format!("Anchor not found: #{fragment}"));}
        eprintln!("M19 ANCHOR #{} y={}",fragment,y);
        Ok(y as u32)
    }
    fn close(&mut self) {''')
rep('        self.session=Some(page);self.reflow(0)','''        self.session=Some(page);self.reflow(0)?;
        if let Some(f)=fragment(self.history.current().as_str()).map(str::to_owned){
            if let Ok(y)=self.session.as_ref().unwrap().fragment_scroll(&f){self.reflow(y)?;}
        }
        Ok(())''')
rep('        page.resources.preview=0;','''        if let Some(f)=fragment(self.history.current().as_str()){
            if let Ok(y)=page.fragment_scroll(f){view=page.render(vp.w,vp.h,y,None,Some(view))?;}
        }
        page.resources.preview=0;''')
rep('''            if href.starts_with('#'){return Err("fragment navigation pending".into());}
            let url=session.final_url.resolve(&href);''','''            let base=without_fragment(session.final_url.as_str());
            let path=without_fragment(&href);
            let mut url=if path.is_empty(){Url::new(base)}else{session.final_url.resolve(path)};
            if let Some(f)=fragment(&href){url=Url::new(format!("{}#{f}",url.as_str()));}''')
rep('    fn compose(&self)->MemSurface {','''    fn same_document(&mut self)->R<bool>{
        let Some(s)=self.session.as_ref() else{return Ok(false);};
        let raw=self.history.current().as_str();
        if without_fragment(raw)!=without_fragment(s.final_url.as_str()){return Ok(false);}
        let fragment=fragment(raw).unwrap_or("");
        let y=s.fragment_scroll(fragment)?;
        self.reflow(y)?;Ok(true)
    }
    fn compose(&self)->MemSurface {''')
# Show current fragment in the address field, not stripped response URL.
rep('        let url=self.session.as_ref().map(|s|s.final_url.as_str()).unwrap_or(self.history.current().as_str());',
'''        let url=if fragment(self.history.current().as_str()).is_some(){self.history.current().as_str()}else{self.session.as_ref().map(|s|s.final_url.as_str()).unwrap_or(self.history.current().as_str())};''')
rep('''                    if x11_point_in_rect(lay.back,x,y){reload=app.history.back();}
                    else if x11_point_in_rect(lay.forward,x,y){reload=app.history.forward();}''','''                    if x11_point_in_rect(lay.back,x,y){if app.history.back(){match app.same_document(){Ok(same)=>reload=!same,Err(e)=>app.status=e}}}
                    else if x11_point_in_rect(lay.forward,x,y){if app.history.forward(){match app.same_document(){Ok(same)=>reload=!same,Err(e)=>app.status=e}}}''')
rep('''                            Ok(Some(url))=>{app.history.navigate(url);reload=true;}''','''                            Ok(Some(url))=>{
                                let has_fragment=fragment(url.as_str()).is_some();
                                app.history.navigate(url);
                                if has_fragment{match app.same_document(){Ok(same)=>reload=!same,Err(e)=>app.status=e}}else{reload=true;}
                            }''')
# Diagnostic follows the actual hit and same-document navigation logic in one process.
rep('    if mode=="--m18-progress" {','''    if mode=="--m19-follow" {
        if args.len()!=5{return Err("usage --m19-follow URL X Y OUT.png".into());}
        let mut app=App::new(resolve_url(&args[1]),trusted,DEFAULT_W,DEFAULT_H);
        app.load()?;
        let x=args[2].parse().map_err(err)?;let y=args[3].parse().map_err(err)?;
        let url=app.hit(x,y)?.ok_or("no link at point")?;
        println!("M19 FOLLOW {}",url.as_str());
        app.history.navigate(url);
        if !app.same_document()?{app.load()?;}
        println!("M19 FOLLOW SCROLL {}",app.view.as_ref().unwrap().scroll);
        std::fs::write(&args[4],raster::encode_png(&app.compose())).map_err(err)?;
        return Ok(());
    }
    if mode=="--m18-progress" {''')
p.write_text(s)
