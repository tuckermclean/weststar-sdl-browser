#!/usr/bin/env python3
"""Replace H01 subprocess Session, preserve the actual address/history/X11/fbdev shell."""
from pathlib import Path
import sys
src=Path(sys.argv[1]).read_text()
session=Path(sys.argv[2]).read_text()
out=Path(sys.argv[3])
def sub(a,b):
    global src
    if src.count(a)!=1: raise ValueError(f"anchor {a[:120]} count {src.count(a)}")
    src=src.replace(a,b)
a=src.index("struct Session {")
b=src.index("struct App {",a)
src=src[:a]+session+"\n"+src[b:]
sub("use std::collections::HashMap;\n","")
sub("use std::io::{BufRead, BufReader, Read, Write};\n","")
sub("use std::path::PathBuf;\n","")
sub("use std::process::{Command, Stdio};\n","")
sub("const LIMIT: usize = 256*1024;\nconst SHEET_TOTAL: usize = 512*1024;\n","")
a=src.index("fn decode_hex(");b=src.index("fn allowed(",a)
src=src[:a]+src[b:]
sub("Trusted documents only; no JS, no image decoder in H01.","Trusted documents only; no JS. Experimental single-static M13 renderer.")
sub('const DEFAULT_W: u32 = 640;','const DEFAULT_W: u32 = 800;')
# Preserve original external interface, add a chrome-independent gate that
# exercises in-process navigate/paint/scroll/close rather than spawn per frame.
sub('    let mode=args[0].clone();','''    let mode=args[0].clone();
    if mode=="--m13-replay" {
        if args.len()<3{return Err("usage --m13-replay OUTDIR URL [URL ...]".into());}
        let dir=std::path::Path::new(&args[1]);
        std::fs::create_dir_all(dir).map_err(err)?;
        for (i, source) in args[2..].iter().enumerate(){
            let mut session=Session::load(&resolve_url(source),trusted)?;
            for (j,y) in [0,480,0].into_iter().enumerate(){
                let v=session.render(800,480,y,None)?;
                let mut ppm=format!("P6\\n{} {}\\n255\\n",v.w,v.h).into_bytes();
                ppm.extend_from_slice(&v.rgb);
                std::fs::write(dir.join(format!("{i}-{j}.ppm")),ppm).map_err(err)?;
                eprintln!("M13 FRAME {i} {j} height={} scroll={}",v.doc_height,v.scroll);
            }
        }
        return Ok(());
    }''')
# In browser shell keep title distinct from baseline; help name produced by
# pinned H01 otherwise remains useful.
src=src.replace("H01","M13")
out.write_text(src)
