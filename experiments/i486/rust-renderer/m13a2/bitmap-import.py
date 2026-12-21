#!/usr/bin/env python3
"""Losslessly repack existing X.Org PCF strikes; no outline rasterization.

The experimental executable retains the established T01 atlas interface.
Only selected codepoints and native bitmap sizes are copied; no antialiasing,
resampling, synthetic italic, or FreeType/Pillow font rendering.
"""
from pathlib import Path
import gzip
import hashlib
import json
import re
import subprocess
import sys
import tempfile

EXTRA=[0x0106,0x0107,0x010c,0x010d,0x0110,0x0111,0x0160,0x0161,0x017d,0x017e,0x0152,0x0153,0x0178,0x2013,0x2014,0x2018,0x2019,0x201a,0x201c,0x201d,0x201e,0x2022,0x2026,0x2032,0x2033,0x20ac,0x2212,0xfffd]
CHARS=list(range(32,127))+list(range(160,256))+EXTRA
SIZES=(8,10,12,14,16,18,20,24,32)
FACES=(("helvR","helvO","helvB","helvBO"),("timR","timI","timB","timBI"))

def parse_bdf(text):
    props={}; glyphs={}; g=None; bitmap=False
    for line in text.splitlines():
        key,_,val=line.strip().partition(" ")
        if key=="STARTCHAR":
            g={"rows":[]};bitmap=False
        elif key=="ENDCHAR":
            assert g is not None
            code=g.get("ENCODING",-1)
            if code>=0:
                w,h,x,y=g["BBX"]
                advance=g["DWIDTH"][0]
                assert len(g["rows"])==h
                stride=(w+7)//8
                rows=b"".join(bytes.fromhex(row) for row in g["rows"])
                assert len(rows)==stride*h
                # BDF BBX y is bottom relative to baseline; T01 y is top
                # relative to baseline, positive down.
                glyphs[code]=(advance,x,-y-h,w,h,rows)
            g=None;bitmap=False
        elif g is not None:
            if key=="BITMAP":bitmap=True
            elif bitmap:g["rows"].append(key)
            elif key=="ENCODING":g[key]=int(val.split()[0])
            elif key in ("BBX","DWIDTH"):g[key]=tuple(map(int,val.split()))
        elif key in ("PIXEL_SIZE","FONT_ASCENT","FONT_DESCENT"):
            props[key]=int(val)
    assert all(k in props for k in ("PIXEL_SIZE","FONT_ASCENT","FONT_DESCENT"))
    assert 32 in glyphs and 65 in glyphs and 63 in glyphs
    return props,glyphs

def unpack(path):
    with tempfile.NamedTemporaryFile(suffix=".pcf") as f:
        f.write(gzip.decompress(path.read_bytes()));f.flush()
        return parse_bdf(subprocess.check_output(["pcf2bdf",f.name],text=True))

def encode(glyphs):
    data=bytearray();metrics=[]
    for cp in CHARS:
        advance,x,y,w,h,rows=glyphs.get(cp,glyphs.get(0xfffd,glyphs[63]))
        assert 0<=advance*64<=65535 and -128<=x<=127 and -128<=y<=127
        assert 0<=w<=255 and 0<=h<=255 and len(data)<=65535
        metrics.append((len(data),advance*64,x,y,w,h))
        data.extend(rows)
    assert len(data)<=65535
    return metrics,data

def main(out):
    out.mkdir(parents=True,exist_ok=True)
    lines=["/* Existing X.Org PCF glyphs, losslessly repacked. See manifest/license. */",
        "#include <stdint.h>",
        "typedef struct { uint16_t off,adv; int8_t x,y; uint8_t w,h; } T01Glyph;",
        "typedef struct { const T01Glyph *glyph; const uint8_t *bits; uint8_t size,asc,desc; } T01Strike;",
        "typedef struct { uint8_t index,scale; } T01Choice;",
        "static const uint16_t t01_extra[]={"+",".join(map(str,EXTRA))+"};"]
    entries=[];manifest=[];tables=[]
    for family in FACES:
        weight_rows=[]
        for prefix in family:
            sources=[]
            for dpi in ("75dpi","100dpi"):
                for path in sorted((Path("/usr/share/fonts/X11")/dpi).glob(prefix+"[0-9][0-9].pcf.gz")):
                    if not re.fullmatch(prefix+r"\d\d\.pcf\.gz",path.name):continue
                    props,glyphs=unpack(path)
                    sources.append((props["PIXEL_SIZE"],dpi,path,props,glyphs))
            assert sources,f"No PCF files for {prefix}"
            selected=[]
            for px in SIZES:
                source=min(sources,key=lambda s:(abs(s[0]-px),s[1]!="75dpi",s[0]))
                if source not in selected:selected.append(source)
            indices=[]
            for size,dpi,path,props,glyphs in selected:
                i=len(entries);assert i<256
                name=f"x11_{i}";metrics,data=encode(glyphs)
                lines.append(f"static const T01Glyph {name}_glyph[]={{"+",".join("{"+",".join(map(str,row))+"}" for row in metrics)+"};")
                lines.append(f"static const uint8_t {name}_bits[]={{"+",".join(map(str,data))+"};")
                entries.append(f"{{{name}_glyph,{name}_bits,{size},{props['FONT_ASCENT']},{props['FONT_DESCENT']}}}")
                indices.append((i,size))
                manifest.append({"strike":i,"face":prefix,"native_px":size,"ascent":props["FONT_ASCENT"],"descent":props["FONT_DESCENT"],"source":str(path),"source_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"bitmap_bytes":len(data),"metrics_bytes":len(metrics)*8,"missing_codepoints":[c for c in CHARS if c not in glyphs]})
            choices=[]
            for px in range(129):
                # Prefer a native size. Above all available native sizes,
                # integer enlargement is permitted, never fractional.
                factors=range(1,17) if px>max(s for _,s in indices)+2 else (1,)
                i,scale=min(((i,k) for i,s in indices for k in factors),key=lambda t:(abs(next(s for q,s in indices if q==t[0])*t[1]-px),t[1]))
                choices.append("{%d,%d}"%(i,scale))
            weight_rows.append("{"+",".join(choices)+"}")
        tables.append("{"+",".join(weight_rows)+"}")
    lines.append("static const T01Strike t01_strikes[]={"+",".join(entries)+"};")
    lines.append("static const T01Choice t01_choices[2][4][129]={"+",".join(tables)+"};")
    (out/"atlas.h").write_text("\n".join(lines)+"\n")
    (out/"atlas-manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    for package in ("xfonts-75dpi","xfonts-100dpi"):
        path=Path("/usr/share/doc")/package/"copyright"
        assert path.is_file()
        (out/(package+"-copyright.txt")).write_bytes(path.read_bytes())
    print("M13 XORG native strikes",len(entries),"payload bytes",sum(m["bitmap_bytes"]+m["metrics_bytes"] for m in manifest))

if __name__=="__main__":main(Path(sys.argv[1]))
