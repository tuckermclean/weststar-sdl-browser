#!/usr/bin/env python3
"""Host QEMU-user smoke + images; NOT a guest memory or 486 timing test."""
from pathlib import Path
import sys, subprocess, json
from PIL import Image
root=Path(sys.argv[1])
evidence=Path(sys.argv[2]); evidence.mkdir(parents=True,exist_ok=True)
rows=[]
points=[(0,0,"123456"),(211,43,"123456"),(205,20,"dceeff"),(215,20,"ffffff"),(10,50,"d03030"),(55,50,"ffffff"),(65,50,"208040"),(115,50,"ffffff"),(10,75,"2040c0"),(44,75,"ffffff"),(55,75,"e0c020"),(112,75,"ffffff"),(10,100,"8030a0"),(70,100,"208080"),(130,100,"ffffff"),(319,159,"ffffff")]
for case in ("w06","article","stress"):
    for engine in ("weststar","stele"):
        output=evidence/f"{engine}-{case}.{'ppm' if engine=='weststar' else 'png'}"
        output.unlink(missing_ok=True)
        src=root/"fixtures"/f"{case}.html"
        args=[str(src),str(output),"800","480"] if engine=="weststar" else ["--headless","--dump-png",str(src),str(output),"--viewport-height","480"]
        row={"engine":engine,"fixture":case}
        try:
            with (evidence/f"{engine}-{case}.log").open("wb") as log:
                p=subprocess.run(["qemu-i386","-cpu","486",str(root/engine),*args],stdout=log,stderr=subprocess.STDOUT,timeout=60)
            row["rc"]=p.returncode
            if p.returncode==0:
                with Image.open(output) as im:
                    im=im.convert("RGB");row["dimensions"]=list(im.size)
                    row["valid"]=im.size==(800,480)
                    if case=="w06" and row["valid"]:
                        checks=[{"x":x,"y":y,"expected":want,"actual":bytes(im.getpixel((x,y))).hex()} for x,y,want in points]
                        row["css_pixels_passed"]=sum(c["actual"]==c["expected"] for c in checks)
                        row["css_pixels_total"]=len(checks);row["checks"]=checks
                    im.save(evidence/f"{engine}-{case}-preview.png")
                data=output.read_bytes();hv=2166136261
                for b in data: hv=((hv^b)*16777619)&0xffffffff
                row["fnv32"]=f"{hv:08x}"
        except (subprocess.TimeoutExpired,OSError,ValueError) as ex:
            row["error"]=str(ex)
        rows.append(row)
        print(json.dumps(row),flush=True)
(evidence/"host-smoke.json").write_text(json.dumps(rows,indent=2)+"\n")
# The benchmark must record failed renders instead of removing them from evidence.
