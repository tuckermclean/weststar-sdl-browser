#!/usr/bin/env python3
"""Host-only compiler for compact 1-bit font strikes. No runtime FreeType."""
import hashlib,json,sys
from pathlib import Path
from PIL import ImageFont, features
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
extra=[0x0106,0x0107,0x010c,0x010d,0x0110,0x0111,0x0160,0x0161,0x017d,0x017e,0x0152,0x0153,0x0178,0x2013,0x2014,0x2018,0x2019,0x201a,0x201c,0x201d,0x201e,0x2022,0x2026,0x2032,0x2033,0x20ac,0x2212,0xfffd]
chars=list(range(32,127))+list(range(160,256))+extra
lines=["/* Generated from Liberation fonts; refer to font manifest and license. */",
       "#include <stdint.h>",
       "typedef struct { uint16_t off,adv; int8_t x,y; uint8_t w,h; } T01Glyph;",
       "typedef struct { const T01Glyph *glyph; const uint8_t *bits; uint8_t size,asc,desc; } T01Strike;",
       "static const uint16_t t01_extra[]={"+",".join(map(str,extra))+"};"]
manifest={"freetype_host":features.version("freetype2"),"glyphs":len(chars),"strikes":[]}
entries=[]
for family in ("Sans","Serif"):
 for weight in ("Regular","Bold"):
  fn=f"Liberation{family}-{weight}.ttf"
  paths=sorted(Path('/usr/share/fonts/truetype').glob('liberation*/'+fn))
  if not paths:raise SystemExit("Missing "+fn)
  path=paths[0]
  for size in (12,16):
   font=ImageFont.truetype(str(path),size,layout_engine=ImageFont.Layout.BASIC)
   asc,desc=font.getmetrics();bits=bytearray();rows=[]
   for cp in chars:
    c=chr(cp);mask,(x,y)=font.getmask2(c,mode="1",anchor="ls");w,h=mask.size
    adv=round(font.getlength(c)*64);data=bytes(mask)
    assert 0<=adv<65536 and -128<=x<128 and -128<=y<128 and 0<=w<=255 and 0<=h<=255 and len(bits)<65536
    rows.append((len(bits),adv,x,y,w,h))
    for r in range(h):
     for col in range(0,w,8):
      bits.append(sum((128>>k) for k in range(min(8,w-col)) if data[r*w+col+k]))
   name=f"t01_{family.lower()}_{weight.lower()}_{size}"
   lines.append(f"static const T01Glyph {name}_glyph[]={{"+",".join("{"+",".join(map(str,row))+"}" for row in rows)+"};")
   lines.append(f"static const uint8_t {name}_bits[]={{"+",".join(map(str,bits))+"};")
   entries.append(f"{{{name}_glyph,{name}_bits,{size},{asc},{desc}}}")
   manifest["strikes"].append(dict(family=family,weight=weight,size=size,asc=asc,desc=desc,bitmap_bytes=len(bits),metric_bytes=len(rows)*8,source=fn,source_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
lines.append("static const T01Strike t01_strikes[]={"+",".join(entries)+"};")
(out/"atlas.h").write_text("\n".join(lines)+"\n")
(out/"atlas-manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
for p in (Path('/usr/share/doc/fonts-liberation/copyright'),Path('/usr/share/doc/fonts-liberation2/copyright')):
 if p.exists():
  (out/"font-license.txt").write_bytes(p.read_bytes());break
else:raise SystemExit("Missing Liberation font license")
print("atlas payload bytes",sum(x["bitmap_bytes"]+x["metric_bytes"] for x in manifest["strikes"]))
