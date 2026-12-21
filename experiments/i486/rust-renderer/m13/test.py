"""CPU-486 execution gate; server delivers ordinary encoded assets."""
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
import subprocess, sys, threading, json, re
from PIL import Image

root=Path(sys.argv[1]).resolve()
binary=Path(sys.argv[2]).resolve()
control=Path(sys.argv[3]).resolve()
results=Path(sys.argv[4]).resolve()
results.mkdir(parents=True,exist_ok=True)
synthetic=root/"m13-smoke"
synthetic.mkdir(parents=True,exist_ok=True)
pixels={"red.png":(210,30,40),"green.jpg":(30,190,50),"blue.gif":(35,60,210)}
for name,color in pixels.items():
    Image.new("RGB",(32,32),color).save(synthetic/name)
(synthetic/"theme.css").write_text("body{margin:0;background:#fff;font:16px sans-serif} .marker{background:#6010a0;width:180px;height:48px} p{margin:18px 0}")
(synthetic/"index.html").write_text('<!doctype html><html><head><link rel="stylesheet" href="theme.css"></head><body><div class="marker">M13</div><p><img src="red.png" width="64" height="64"><img src="green.jpg" width="64" height="64"><img src="blue.gif" width="64" height="64"></p><a href="next.html">Next</a>'+"<p>Scrolling text</p>"*60+"</body></html>")
(synthetic/"next.html").write_text('<html><body style="margin:0;background:#f1d971"><h1>Second page</h1><p>Same process navigation.</p></body></html>')
(synthetic/"parity.html").write_text('<!doctype html><html><head><style>body{margin:0;color:#223344}p{margin:20px} .flex{display:flex;justify-content:space-between;background:#679abc}</style></head><body><div class="flex"><b>Left</b><b>Right</b></div>'+'<p>Retained document parity.</p>'*50+'</body></html>')
requests=[]
class Handler(SimpleHTTPRequestHandler):
    def do_GET(self):
        requests.append(self.path)
        return super().do_GET()
    def log_message(self,*args): pass
server=ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
base=f"http://127.0.0.1:{server.server_port}"
def run_cases(label,*paths,timeout=180):
    dest=results/label
    dest.mkdir(exist_ok=True)
    cmd=["qemu-i386","-cpu","486",str(binary),"--trusted-network","--m13-replay",str(dest)]+[base+"/"+p for p in paths]
    try:
        p=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout)
        code=p.returncode;log=p.stdout.decode(errors="replace")
    except subprocess.TimeoutExpired as e:
        code=124;log=(e.stdout or b"").decode(errors="replace")
    (results/f"{label}.log").write_text(log)
    for ppm in dest.glob("*.ppm"):
        with Image.open(ppm) as im: im.save(ppm.with_suffix(".png"))
        ppm.unlink()
    return code,log,dest
def read_rgb(path):
    with Image.open(path) as im:
        assert im.size==(800,480)
        return im.convert("RGB").tobytes()
try:
    code,log,dest=run_cases("smoke","m13-smoke/index.html","m13-smoke/next.html","m13-smoke/index.html","m13-smoke/parity.html")
    assert code==0,log[-3000:]
    assert log.count("M13 OPEN ")==4,log
    assert log.count("M13 FRAME ")==12,log
    for name in pixels:
        assert re.search(r"M13 IMAGE .*"+re.escape(name)+r" 32x32 4096",log),log
        assert requests.count("/m13-smoke/"+name)==2,requests
    assert requests.count("/m13-smoke/theme.css")==2
    assert "M13 CSS " in log
    first=read_rgb(dest/"0-0.png")
    assert first==read_rgb(dest/"0-2.png")==read_rgb(dest/"2-0.png"),"retained/reopened first frame differs"
    assert first!=read_rgb(dest/"0-1.png"),"scroll did not change frame"
    assert first!=read_rgb(dest/"1-0.png"),"navigation did not change frame"
    im=Image.open(dest/"0-0.png").convert("RGB")
    colors=im.getcolors(800*480)
    for name,expected in {**pixels,"css":(96,16,160)}.items():
        n=sum(count for count,color in colors if max(abs(a-b) for a,b in zip(color,expected))<=6)
        assert n>=1000,(name,expected,n)
    assert not any(".bgra" in path for path in requests)
    html=(synthetic/"parity.html").read_bytes()
    cmd=["qemu-i386","-cpu","486",str(control),"800","480","0","-1","-1",str(len(html))]
    ref=subprocess.run(cmd,input=html+b"QUIT\n",stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120)
    assert ref.returncode==0,ref.stderr.decode(errors="replace")
    header,rest=ref.stdout.split(b"\n",1)
    assert header.startswith(b"READY "),header
    assert rest[800*480*3:].startswith(b"IDLE 0 "),rest[-80:]
    assert rest[:800*480*3]==read_rgb(dest/"3-0.png"),"M11 pixel parity failed on inline CSS fixture"
    print("M13_SMOKE_OK: CSS, decoded PNG/JPEG/GIF, retain/scroll, re-open, pixel parity")
    report=[]
    for case in ("simple","wikipedia-486","zen-214","flex-grid"):
        if not (root/case/"index.html").is_file():continue
        code,log,folder=run_cases(case,case+"/index.html")
        report.append({"case":case,"exit":code,"frames":len(list(folder.glob("*.png"))),"decoded_images":log.count("M13 IMAGE "),"omitted_resources":log.count("M13 OMIT ")})
    (results/"replay.json").write_text(json.dumps(report,indent=2))
    print("M13_REPLAY_RESULTS",json.dumps(report))
finally:
    server.shutdown()
    (results/"requests.json").write_text(json.dumps(requests,indent=2))
