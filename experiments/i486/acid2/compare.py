#!/usr/bin/env python3
"""Capture actual rendering, even when the test fails. No engine changes."""
from pathlib import Path
import sys,subprocess,re,json,hashlib,urllib.parse
from PIL import Image,ImageDraw,ImageFont
p=Path(sys.argv[1]).resolve()
ev=p/"evidence"
raw=(ev/"test.html").read_text()
# The original test intentionally places #top 100em down the document.
# Our command-line renderers cannot follow a fragment/scroll to that anchor.
# The separate diagnostic removes the intro from layout and the top margin
# (not fixed-position offsets). This is NOT a standards-conformance test.
pat=r'<link\b[^>]*href="(data:text/css,[^"]+)"[^>]*>'
m=re.search(pat,raw,re.I)
assert m,"preferred data stylesheet changed"
css=urllib.parse.unquote(m.group(1).split(",",1)[1])
anchored=raw[:m.start()]+"<style>"+css+"</style>"+raw[m.end():]
anchored=anchored.replace("</head>","<style>.intro {display:none} #top {margin-top:0}</style></head>",1)
(ev/"anchored-inline.html").write_text(anchored)
# Remove unavailable resources only: do not paint substitute yellow/eye
# pixels, repair invalid CSS, or change the face's layout rules.
offline=re.sub(r'url\(\s*(?:"[^"]*"|\'[^\']*\'|[^)]*)\)',"none",anchored,flags=re.I)
offline=re.sub(r'\s+(?:data|src|href)\s*=\s*"[^"]*"','',offline,flags=re.I)
(ev/"css-only.html").write_text(offline)
# Additional fallback in case an unsupported object/image element itself
# aborts the offline driver. Clearly a separate, more modified diagnostic.
shapes=re.sub(r'</?object\b[^>]*>','',offline,flags=re.I)
shapes=re.sub(r'<img\b[^>]*>','',shapes,flags=re.I)
(ev/"css-shapes.html").write_text(shapes)
variants=("test","anchored-inline","css-only","css-shapes")
engines=("stele","weststar")
reference=Image.open(ev/"reference.png").convert("RGB")
assert reference.size==(168,168)
reference.save(ev/"reference-face.png")
rows=[]
for case in variants:
    for engine in engines:
        binary=p/"bin"/engine
        suffix="png" if engine=="stele" else "ppm"
        output=ev/f"{engine}-{case}.{suffix}"
        outpng=ev/f"{engine}-{case}-actual.png"
        log=ev/f"{engine}-{case}.log"
        output.unlink(missing_ok=True);outpng.unlink(missing_ok=True)
        inp=ev/f"{case}.html"
        args=["--headless","--dump-png",str(inp),str(output),"--viewport-height","480"] if engine=="stele" else [str(inp),str(output),"800","480"]
        row={"engine":engine,"fixture":case,"formal_acid2_pass":False,"valid_image":False}
        try:
            with log.open("wb") as f:
                proc=subprocess.run(["qemu-i386","-cpu","486",str(binary),*args],stdout=f,stderr=subprocess.STDOUT,timeout=30,cwd=p)
            row["rc"]=proc.returncode
        except subprocess.TimeoutExpired:
            row["rc"]="timeout"
        if output.exists():
            try:
                with Image.open(output) as im:
                    rgb=im.convert("RGB")
                    row["dimensions"]=list(rgb.size)
                    row["valid_image"]=row["rc"]==0 and rgb.size==(800,480)
                    rgb.save(outpng)
                    row["image_sha256"]=hashlib.sha256(rgb.tobytes()).hexdigest()
                    # Fixed face rectangle of official anchored reference.
                    # Diagnostic only: not an Acid2 pass criterion, not a score.
                    if row["valid_image"] and case!="test":
                        crop=rgb.crop((72,108,240,276))
                        crop.save(ev/f"{engine}-{case}-face.png")
                        row["face_exact_pixels"]=sum(a==b for a,b in zip(crop.getdata(),reference.getdata()))
                        row["face_pixels_total"]=168*168
            except (ValueError,OSError) as e:
                row["image_error"]=str(e)
        if not row["valid_image"]:
            row["log_tail"]=log.read_text(errors="replace")[-1000:]
        rows.append(row);print(json.dumps(row),flush=True)
(ev/"results.json").write_text(json.dumps(rows,indent=2)+"\n")
# Show original and all diagnostics as actual pixels, never a mock rendering.
font=ImageFont.load_default()
w,h=420,352
sheet=Image.new("RGB",(w*3,h*len(variants)),(235,235,235));draw=ImageDraw.Draw(sheet)
for j,case in enumerate(variants):
    for i,engine in enumerate(("reference",*engines)):
        x,y=i*w,j*h
        draw.rectangle((x+3,y+3,x+w-4,y+h-4),fill="white")
        draw.text((x+10,y+9),f"{engine.upper()} / {case}",fill="black",font=font)
        if engine=="reference":
            # Just the official face image at its reference page position;
            # title omitted, not a screenshot of the entire reference page.
            sheet.paste(reference,(x+10+72,y+31+108))
            draw.text((x+10,y+h-20),"Official 168x168 face asset; title omitted",fill="black",font=font)
        else:
            row=next(r for r in rows if r["engine"]==engine and r["fixture"]==case)
            img=ev/f"{engine}-{case}-actual.png"
            if img.exists() and row["valid_image"]:
                with Image.open(img) as im:
                    sheet.paste(im.crop((0,0,400,300)),(x+10,y+31))
                draw.text((x+10,y+h-20),"Actual output, top-left 400x300",fill="black",font=font)
            else:
                draw.text((x+10,y+50),f"No successful render (rc={row['rc']})",fill="black",font=font)
                text=row.get("log_tail","").strip().splitlines()
                for k,line in enumerate(text[-5:]):
                    draw.text((x+10,y+75+k*18),line[:62],fill="black",font=font)
sheet.save(ev/"comparison.png")
print("ACID2_CAPTURE_COMPLETE (not conformance pass)")
