// SPDX-License-Identifier: GPL-3.0-or-later
// S01b: native Southstar HTML parser, DOM, stylesheet parser and cascade.
// No replacement rendering, no claiming pixel correctness.
use southstar_dom::{Node, children, index::find_by_id};
use southstar_css::{OwnedSheet, StyleMap, Prop, compute_styles};
use std::{fs,time::Instant};

fn walk(root:Node<'_>)->Vec<Node<'_>>{
    let mut out=Vec::new();let mut todo=vec![root];
    while let Some(n)=todo.pop(){out.push(n);let ch:Vec<_>=children(n).collect();todo.extend(ch.into_iter().rev());}
    out
}
fn sheet_text(node:Node<'_>)->Vec<u8>{
    let mut buf=Vec::new();
    // Style elements contain raw text; preserve document order.
    for n in children(node) {if let Some(t)=n.text_with_len(){buf.extend_from_slice(t);}}
    buf
}
fn styles(root:Node<'_>)->(Vec<OwnedSheet>,StyleMap,u128,u128){
    southstar_css_media::set_base_viewport(640.,480.);
    southstar_css_media::set_device_size(640.,480.);
    let t=Instant::now();
    // The fixtures are single-document, with no external stylesheet fetch.
    let nodes=walk(root);
    let sheets:Vec<_>=nodes.into_iter().filter(|n| n.element_name()==Some(b"style"))
        .map(|n|OwnedSheet::parse(&sheet_text(n))).collect();
    let sheet_us=t.elapsed().as_micros();
    let t=Instant::now();let map=compute_styles(Some(root),&sheets,&[],None);
    (sheets,map,sheet_us,t.elapsed().as_micros())
}
fn get_color(n:Node<'_>,m:&StyleMap)->Option<[u8;4]>{
    let p=Prop::from_name(b"color")?;
    m.get(n.as_ptr())?.value_at(p.id())?.color_rgba()
}
fn selftest(){
    let input=br#"<!doctype html><style>
       p { color: red; width: 40px; }
       #target { --tone: #123456; color: var(--tone); width: 100px; }
       @media (max-width: 700px) { p#target { width: 101px; } }
       #child { display: inline; }
       </style><p id=target><span id=child>A&amp;B</span></p>"#;
    let tree=southstar_html_parser::parse_document(input,false);
    let root=tree.root();let (_s,m,_,_)=styles(root);
    let target=find_by_id(root,c"target").expect("target");
    let child=find_by_id(root,c"child").expect("child");
    assert_eq!(get_color(target,&m),Some([18,52,86,255]),"specificity and custom property");
    assert_eq!(get_color(child,&m),Some([18,52,86,255]),"inheritance");
    let width=m.get(target.as_ptr()).unwrap().value_at(Prop::from_name(b"width").unwrap().id()).unwrap().length();
    assert_eq!(width,Some((101.,0)),"media query");
    println!("S01_SELFTEST cascade ok");
}
fn main(){
    let mut args=std::env::args().skip(1);
    match args.next().as_deref(){
        Some("--selftest")=>selftest(),
        Some("--measure")=>{
            let data=fs::read(args.next().expect("HTML file")).expect("read HTML");
            let t=Instant::now();let tree=southstar_html_parser::parse_document(&data,false);
            let parse_us=t.elapsed().as_micros();let root=tree.root();
            let n=walk(root).len();assert!(n>1);
            let (s,m,sheet_us,cascade_us)=styles(root);assert!(!m.is_empty());
            println!("S01_STAGE stage=parse elapsed_us={parse_us} bytes={} nodes={n}",data.len());
            println!("S01_STAGE stage=stylesheet elapsed_us={sheet_us} sheets={}",s.len());
            println!("S01_STAGE stage=cascade elapsed_us={cascade_us} styled_nodes={}",m.len());
            // Retain both the DOM and style map to observe peak residency.
            std::hint::black_box((&tree,&s,&m));std::thread::sleep(std::time::Duration::from_millis(100));
        }
        _=>{eprintln!("usage: s01-cascade --selftest | --measure FILE");std::process::exit(2);}
    }
}
