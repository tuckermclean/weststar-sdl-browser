// SPDX-License-Identifier: GPL-3.0-or-later
// S01a: actual Southstar parser, minimal measurement-only TreeSink.
use southstar_html5::{Attrs, ElementName, Position, Positions, TreeSink, QuirksMode, parse_document};
use std::{fs, time::Instant};

#[derive(Default)]
struct Node {
    name: Vec<u8>, text: Vec<u8>, attrs: Vec<(Vec<u8>,Vec<u8>)>,
    parent: Option<usize>, children: Vec<usize>, template: Option<usize>,
}
struct Sink { nodes: Vec<Node> }
impl Sink {
    fn new() -> Self { Self { nodes: vec![Node { name:b"#document".to_vec(),..Node::default() }] } }
    fn alloc(&mut self, name: &[u8], text: &[u8]) -> usize {
        let index=self.nodes.len();
        self.nodes.push(Node {name:name.to_vec(),text:text.to_vec(),..Node::default()});index
    }
    fn insert(&mut self, parent:usize, child:usize, before:Option<usize>) {
        self.remove(child);
        let pos=before.and_then(|b|self.nodes[parent].children.iter().position(|x|*x==b))
            .unwrap_or(self.nodes[parent].children.len());
        self.nodes[parent].children.insert(pos,child);self.nodes[child].parent=Some(parent);
    }
    fn text_at(&mut self, parent:usize, text:&[u8], before:Option<usize>) {
        let list=&self.nodes[parent].children;
        let pos=before.and_then(|b|list.iter().position(|x|*x==b)).unwrap_or(list.len());
        if let Some(&last)=pos.checked_sub(1).and_then(|i|list.get(i)) {
            if self.nodes[last].name==b"#text" {
                self.nodes[last].text.extend_from_slice(text);return;
            }
        }
        let n=self.alloc(b"#text",text);self.insert(parent,n,before);
    }
    fn stats(&self)->(usize,usize) {
        let (mut n,mut bytes)=(0,0);let mut todo=vec![0];
        while let Some(i)=todo.pop() {
            n+=1;bytes+=self.nodes[i].text.len();
            todo.extend(self.nodes[i].children.iter().copied());
            if let Some(t)=self.nodes[i].template {todo.push(t);}
        }(n,bytes)
    }
}
impl TreeSink for Sink {
    type Handle=usize;
    fn document(&self)->usize {0}
    fn positions(&self)->Positions {Positions::None}
    fn create_element(&mut self,name:ElementName<'_>,attrs:Attrs<'_>,_:Position)->usize {
        let n=self.alloc(name.local.bytes(),b"");
        self.nodes[n].attrs=attrs.map(|a|(a.name.to_vec(),a.value.to_vec())).collect();n
    }
    fn create_comment(&mut self,t:&[u8])->usize {self.alloc(b"#comment",t)}
    fn create_processing_instruction(&mut self,target:&[u8],data:&[u8])->usize {self.alloc(target,data)}
    fn append_doctype(&mut self,n:&[u8],_:&[u8],_:&[u8]) {let i=self.alloc(b"#doctype",n);self.append(0,i);}
    fn append(&mut self,p:usize,c:usize) {self.insert(p,c,None);}
    fn insert_before(&mut self,s:usize,c:usize) {if let Some(p)=self.parent(s){self.insert(p,c,Some(s));}}
    fn append_text(&mut self,p:usize,t:&[u8]) {self.text_at(p,t,None);}
    fn insert_text_before(&mut self,s:usize,t:&[u8]) {if let Some(p)=self.parent(s){self.text_at(p,t,Some(s));}}
    fn parent(&self,n:usize)->Option<usize> {self.nodes[n].parent}
    fn remove(&mut self,n:usize) {
        if let Some(p)=self.nodes[n].parent.take() {
            self.nodes[p].children.retain(|&x| x!=n);
        }
    }
    fn reparent_children(&mut self,from:usize,to:usize) {
        while let Some(&c)=self.nodes[from].children.first(){self.append(to,c);}
    }
    fn template_contents(&mut self,t:usize)->usize {
        if let Some(n)=self.nodes[t].template {return n;}
        let n=self.alloc(b"#template-contents",b"");self.nodes[t].template=Some(n);n
    }
    fn add_missing_attributes(&mut self,e:usize,attrs:Attrs<'_>) {
        let dest=&mut self.nodes[e].attrs;
        for a in attrs {if !dest.iter().any(|p|p.0==a.name){dest.push((a.name.to_vec(),a.value.to_vec()));}}
    }
    fn discard(&mut self,n:usize){self.remove(n);}
}
fn parse(input:&[u8])->(Sink,QuirksMode) {
    let mut s=Sink::new();let mode=parse_document(input,false,&mut s);(s,mode)
}
fn selftest(){
    let (s,q)=parse(b"<!doctype html><table>foster<tr><td>A&amp;B</table><p id=target>Hello <b>world</p><template><em>x</em></template>");
    assert_eq!(q,QuirksMode::NoQuirks);
    let (table_i,table)=s.nodes.iter().enumerate().find(|(_,n)|n.name==b"table").expect("table");
    assert!(table.children.iter().any(|&i|s.nodes[i].name==b"tbody"),"implied tbody");
    let parent=table.parent.expect("parent");
    let mut preceding=s.nodes[parent].children.iter().take_while(|&&x|x!=table_i);
    assert!(preceding.any(|&i|s.nodes[i].text==b"foster"),"foster parenting");
    assert!(s.nodes.iter().any(|n|n.text==b"A&B"),"entity decoding");
    assert!(s.nodes.iter().any(|n|n.name==b"template"&&n.template.is_some()),"template sink");
    println!("S01_SELFTEST parser ok");
}
fn main(){
    let mut args=std::env::args().skip(1);
    match args.next().as_deref(){
        Some("--selftest")=>selftest(),
        Some("--measure")=>{
            let file=args.next().expect("HTML file");let data=fs::read(file).expect("read HTML");
            let t=Instant::now();let (s,q)=parse(&data);let us=t.elapsed().as_micros();
            let (n,text)=s.stats();assert!(n>1);
            println!("S01_STAGE stage=parse elapsed_us={us} bytes={} nodes={n} text_bytes={text} quirks={q:?}",data.len());
            std::hint::black_box(&s);std::thread::sleep(std::time::Duration::from_millis(100));
        }
        _=>{eprintln!("usage: s01-parser --selftest | --measure FILE");std::process::exit(2);}
    }
}
