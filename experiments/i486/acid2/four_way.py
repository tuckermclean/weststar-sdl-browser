#!/usr/bin/env python3
"""Four-way Acid2 baseline. Raw WPT assets unchanged; adaptations separate."""
from pathlib import Path
import base64, hashlib, http.server, json, os, re, subprocess, sys, threading, time
import urllib.parse, urllib.request
from PIL import Image, ImageDraw, ImageChops
p=Path(sys.argv[1]).resolve()
native=Path(sys.argv[2]).resolve()
ev=p/"evidence"
raw=(ev/"test.html").read_text()
# Extra WPT wrapper and pixel reference (pinned Git blobs).
for name,sha in {
    "reftest.html":"80220cee7699343206378306a9e4c3fc0d048093",
    "px-reference.html":"5a350033e3c974c08f58db8c444ff9e2953de480",
    "common/reftest-wait.js":"66106d5bdcf1e77cf3e3ec65fab7bdc2f8e6b393",
}.items():
    req=urllib.request.Request(f"https://api.github.com/repos/web-platform-tests/wpt/git/blobs/{sha}",headers={"User-Agent":"Weststar-Acid2-benchmark","Accept":"application/vnd.github+json"})
    with urllib.request.urlopen(req,timeout=30) as f:
        data=base64.b64decode(json.load(f)["content"])
    assert hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()==sha
    dst=ev/name; dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(data)
# Real HTTP 404 for the WPT pipe=status(404), not the contents of a successful file.
class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw): super().__init__(*a,directory=str(ev),**kw)
    def do_GET(self):
        u=urllib.parse.urlsplit(self.path)
        if u.path=="/404.html" and u.query=="pipe=status(404)":
            body=(ev/"404.html").read_bytes()
            self.send_response(404);self.send_header("Content-Type","text/html")
            self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
        else: super().do_GET()
server=http.server.ThreadingHTTPServer(("127.0.0.1",0),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{server.server_port}/"
# Existing offline adaptations: no engine patches or Acid2-specific engine behavior.
anchored=raw.replace("</head>","<style>.intro {display:none} #top {margin-top:0}</style></head>",1)
(ev/"anchored-native.html").write_text(anchored)
m=re.search(r'<link\b[^>]*href="(data:text/css,[^"]+)"[^>]*>',anchored,re.I)
assert m
css=urllib.parse.unquote(m.group(1).split(",",1)[1])
inline=anchored[:m.start()]+"<style>"+css+"</style>"+anchored[m.end():]
(ev/"anchored-inline.html").write_text(inline)
offline=re.sub(r'url\(\s*(?:"[^"]*"|\'[^\']*\'|[^)]*)\)',"none",inline,flags=re.I)
offline=re.sub(r'\s+(?:data|src|href)\s*=\s*"[^"]*"','',offline,flags=re.I)
(ev/"css-only.html").write_text(offline)
shapes=re.sub(r'</?object\b[^>]*>','',offline,flags=re.I)
shapes=re.sub(r'<img\b[^>]*>','',shapes,flags=re.I)
(ev/"css-shapes.html").write_text(shapes)
engines=("weststar-full","weststar-original","weststar-optimized","stele")
cases=("test","anchored-native","anchored-inline","css-only","css-shapes")
reference=Image.open(ev/"reference.png").convert("RGB")
assert reference.size==(168,168)
rows=[]
def run(engine,case):
    full=engine=="weststar-full"
    executable=native if full else p/"bin"/engine
    suffix="png" if full or engine=="stele" else "ppm"
    output=ev/f"{engine}-{case}.{suffix}"
    log=ev/f"{engine}-{case}.log"
    row={"engine":engine,"fixture":case,"formal_conformance":False,"valid_image":False}
    if not executable.is_file():
        row["rc"]="missing binary";rows.append(row);print(json.dumps(row),flush=True);return
    inp=ev/f"{case}.html"
    if full:
        addr=url+("test.html#top" if case=="test-anchor" else case+".html")
        cmd=[str(executable),"--headless","--viewport=800x480","--settle-ms=500","--time-ms=300",f"--dump=png:{output}",addr]
        if case in ("test","test-anchor","anchored-native","anchored-inline"):cmd.insert(-1,"--inspect=#top")
        if case=="reftest":cmd.insert(-1,"--eval=document.documentElement.className")
    elif engine=="stele":
        cmd=["qemu-i386","-cpu","486",str(executable),"--headless","--dump-png",str(inp),str(output),"--viewport-height","480"]
    else:cmd=["qemu-i386","-cpu","486",str(executable),str(inp),str(output),"800","480"]
    row["binary_sha256"]=hashlib.sha256(executable.read_bytes()).hexdigest()
    try:
        with log.open("wb") as f:
            proc=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,timeout=45,cwd=p)
        row["rc"]=proc.returncode
    except subprocess.TimeoutExpired:row["rc"]="timeout"
    except OSError as e:row["rc"]=str(e)
    if output.is_file():
        try:
            with Image.open(output) as im:
                rgb=im.convert("RGB")
                row["dimensions"]=list(rgb.size)
                row["valid_image"]=row["rc"]==0 and rgb.width==800 and (rgb.height>0 if full else rgb.height==480)
                rgb.save(ev/f"{engine}-{case}-actual.png")
                row["image_sha256"]=hashlib.sha256(rgb.tobytes()).hexdigest()
                if row["valid_image"] and case in cases[1:] and rgb.height>=276:
                    face=rgb.crop((72,108,240,276))
                    face.save(ev/f"{engine}-{case}-face.png")
                    diff=ImageChops.difference(face,reference)
                    diff.save(ev/f"{engine}-{case}-diff.png")
                    row["face_exact_pixels"]=sum(a==b for a,b in zip(face.getdata(),reference.getdata()))
                    row["face_pixels_total"]=168*168
        except (ValueError,OSError) as e:row["image_error"]=str(e)
    if log.exists(): row["log_tail"]=log.read_text(errors="replace")[-1200:]
    rows.append(row);print(json.dumps(row),flush=True)
for case in cases:
    for engine in engines:run(engine,case)
# The full engine receives the actual fragment URL, unmodified WPT iframe
# wrapper, and both reference pages. Headless writes entire layout, not a
# scrolled window; do NOT equate a crop of this dump with a formal reftest.
for case in ("test-anchor","reftest","px-reference","reference"):
    run("weststar-full",case)
# Also capture actual native SDL window with #top and reference page.
def gui(case,addr):
    row={"engine":"weststar-full","fixture":case,"formal_conformance":False,"valid_image":False}
    if not native.is_file():row["rc"]="missing binary";rows.append(row);return
    log=ev/f"{case}.log"
    with log.open("wb") as f:
        proc=subprocess.Popen([str(native),"--window-size=800x600",url+addr],stdout=f,stderr=subprocess.STDOUT,cwd=p)
        try:
            time.sleep(5)
            if proc.poll() is not None:raise RuntimeError(f"native browser exited {proc.returncode}")
            ids=subprocess.check_output(["xdotool","search","--onlyvisible","--pid",str(proc.pid)],text=True,timeout=5).split()
            if not ids:raise RuntimeError("no visible native window")
            target=ev/f"{case}.png"
            subprocess.run(["import","-window",ids[-1],str(target)],check=True,timeout=10)
            with Image.open(target) as im:row["dimensions"]=list(im.size)
            row["rc"]=0;row["valid_image"]=True
        except (subprocess.SubprocessError,OSError,RuntimeError) as e:row["rc"]=str(e)
        finally:
            proc.terminate()
            try:proc.wait(timeout=3)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
    rows.append(row);print(json.dumps(row),flush=True)
for case,addr in (("gui-anchor","test.html#top"),("gui-reference","reference.html"),("gui-wpt-wrapper","reftest.html")):
    gui(case,addr)
server.shutdown()
(ev/"results.json").write_text(json.dumps(rows,indent=2)+"\n")
# Actual unscaled top-left screenshots, separately labelled from reference face.
w,h=420,352
sheet=Image.new("RGB",(w*5,h*len(cases)),(232,232,232))
d=ImageDraw.Draw(sheet)
for j,case in enumerate(cases):
    for i,engine in enumerate(("reference",*engines)):
        x,y=i*w,j*h
        d.rectangle((x+3,y+3,x+w-4,y+h-4),fill="white")
        d.text((x+10,y+8),f"{engine} / {case}",fill="black")
        if engine=="reference":
            sheet.paste(reference,(x+82,y+139))
            d.text((x+10,y+h-20),"168x168 official face; title omitted",fill="black")
            continue
        row=next(r for r in rows if r["engine"]==engine and r["fixture"]==case)
        img=ev/f"{engine}-{case}-actual.png"
        if row["valid_image"]:
            with Image.open(img) as im:
                sheet.paste(im.crop((0,0,min(400,im.width),min(300,im.height))),(x+10,y+31))
            label="Actual output; headless top-left 400x300"
            if "face_exact_pixels" in row:label+=f" ({row['face_exact_pixels']}/28224)"
            d.text((x+10,y+h-20),label,fill="black")
        else:
            d.text((x+10,y+50),f"No successful render: {row['rc']}",fill="black")
            for k,line in enumerate(row.get("log_tail","").strip().splitlines()[-5:]):
                d.text((x+10,y+75+k*18),line[:63],fill="black")
sheet.save(ev/"comparison.png")
# Direct native GUI images with chrome, and raw headless WPT wrapper.
imgs=[(label,ev/name) for label,name in [
    ("Native SDL / direct #top","gui-anchor.png"),
    ("Native SDL / reference","gui-reference.png"),
    ("Native SDL / WPT iframe","gui-wpt-wrapper.png"),
    ("Native headless / WPT iframe","weststar-full-reftest-actual.png"),
    ("Native headless / WPT px reference","weststar-full-px-reference-actual.png"),
] if (ev/name).exists()]
if imgs:
    canvas=Image.new("RGB",(800*2,630*((len(imgs)+1)//2)),(232,232,232)); draw=ImageDraw.Draw(canvas)
    for i,(label,path) in enumerate(imgs):
        x=(i%2)*800;y=(i//2)*630
        draw.text((x+8,y+6),label,fill="black")
        with Image.open(path) as im:canvas.paste(im.crop((0,0,min(800,im.width),min(600,im.height))),(x,y+25))
    canvas.save(ev/"native-comparison.png")
a=ev/"weststar-full-reftest-actual.png";b=ev/"weststar-full-px-reference-actual.png"
if a.exists() and b.exists():
    with Image.open(a) as aa,Image.open(b) as bb:
        if aa.width>=400 and aa.height>=300 and bb.width>=400 and bb.height>=300:
            delta=ImageChops.difference(aa.convert("RGB").crop((0,0,400,300)),bb.convert("RGB").crop((0,0,400,300)))
            delta.save(ev/"native-wpt-headless-diff.png")
            print("Native headless iframe/reference first 400x300 equality:",not delta.getbbox(),"(not formal WPT result)",flush=True)
print("FOUR_WAY_CAPTURE_COMPLETE; failures are evidence, not conformance passes",flush=True)
