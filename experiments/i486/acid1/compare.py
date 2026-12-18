#!/usr/bin/env python3
"""Original XHTML bytes and a clearly labeled HTML transport adaptation."""
from pathlib import Path
import sys,subprocess,json,hashlib,re
from PIL import Image,ImageDraw,ImageFont
p=Path(sys.argv[1]).resolve();ev=p/"evidence"
raw=(ev/"test.xht").read_text()
# Both experimental CLIs are HTML-only. XHTML CDATA markup is not CSS
# in an HTML style raw-text element; remove only the XML wrapper.
# Use standards-mode HTML doctype. Keep all authored CSS and body intact.
assert raw.count("<![CDATA[")==1 and raw.count("]]>")==1
adapted=raw.replace("<![CDATA[","").replace("]]>","")
adapted,n=re.subn(r"^<!DOCTYPE[^>]+>","<!doctype html>",adapted,count=1)
assert n==1
adapted=adapted.replace('<html xmlns="http://www.w3.org/1999/xhtml">','<html>',1)
(ev/"test-html.html").write_text(adapted)
reference=Image.open(ev/"reference.png").convert("RGB")
print("REFERENCE_DIMENSIONS",reference.size,flush=True)
rows=[]
for case,name in (("original","test.xht"),("html","test-html.html")):
    for engine in ("stele","weststar"):
        output=ev/f"{engine}-{case}.{'png' if engine=='stele' else 'ppm'}"
        actual=ev/f"{engine}-{case}-actual.png";log=ev/f"{engine}-{case}.log"
        args=["--headless","--dump-png",str(ev/name),str(output),"--viewport-height","480"] if engine=="stele" else [str(ev/name),str(output),"800","480"]
        row={"engine":engine,"fixture":case,"valid_image":False}
        try:
            with log.open("wb") as f:
                proc=subprocess.run(["qemu-i386","-cpu","486",str(p/"bin"/engine),*args],stdout=f,stderr=subprocess.STDOUT,timeout=30,cwd=p)
            row["rc"]=proc.returncode
        except subprocess.TimeoutExpired:row["rc"]="timeout"
        if output.exists():
            try:
                with Image.open(output) as im:
                    rgb=im.convert("RGB")
                    row["dimensions"]=list(rgb.size)
                    row["valid_image"]=row["rc"]==0 and rgb.size==(800,480)
                    rgb.save(actual)
                    row["image_sha256"]=hashlib.sha256(rgb.tobytes()).hexdigest()
            except (ValueError,OSError) as e:row["image_error"]=str(e)
        if not row["valid_image"]:row["log_tail"]=log.read_text(errors="replace")[-1000:]
        rows.append(row);print(json.dumps(row),flush=True)
(ev/"results.json").write_text(json.dumps(rows,indent=2)+"\n")
font=ImageFont.load_default()
# Preserve 1:1 pixel scale, full reference, and full viewport. Vertical
# panels avoid unreadably shrinking the screenshots on narrow displays.
def sheet(case):
    w=max(800,reference.width)+20
    h=reference.height+2*480+3*42+20
    img=Image.new("RGB",(w,h),"#ececec");d=ImageDraw.Draw(img)
    y=10
    d.text((10,y),"WPT SUPPLIED REFERENCE (original pixels)",fill="black",font=font)
    img.paste(reference,(10,y+25));y+=reference.height+42
    for engine in ("stele","weststar"):
        row=next(r for r in rows if r["engine"]==engine and r["fixture"]==case)
        d.text((10,y),engine.upper()+" / "+("HTML transport adaptation" if case=="html" else "original XHTML bytes via HTML parser"),fill="black",font=font)
        if row["valid_image"]:
            img.paste(Image.open(ev/f"{engine}-{case}-actual.png"),(10,y+25))
        else:
            d.text((10,y+25),f"No successful render (rc={row['rc']})",fill="black",font=font)
            for i,line in enumerate(row.get("log_tail","").splitlines()[-6:]):
                d.text((10,y+45+i*18),line[:100],fill="black",font=font)
        y+=480+42
    img.save(ev/f"comparison-{case}.png")
sheet("original");sheet("html")
print("ACID1_CAPTURE_COMPLETE (not a conformance verdict)")
