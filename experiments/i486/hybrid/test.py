#!/usr/bin/env python3
"""H01 acceptance on the actual i486 binaries, QEMU cpu=486 + controlled HTTP."""
from pathlib import Path
import os,sys,subprocess,threading,http.server,time,json,collections
from PIL import Image
root=Path(__file__).resolve().parents[3]
out=root/"out/hybrid"; fixtures=root/"experiments/i486/hybrid/fixtures"
env=dict(os.environ,STELE_WESTSTAR_WORKER=str(out/"weststar-worker"),STELE_WESTSTAR_QEMU="/usr/bin/qemu-i386")
cmd=["qemu-i386","-cpu","486",str(out/"stele-weststar")]
requests=[]
class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw):super().__init__(*a,directory=str(fixtures),**kw)
    def do_GET(self):requests.append(self.path);super().do_GET()
server=http.server.ThreadingHTTPServer(("127.0.0.1",0),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{server.server_port}/page.html"
def run(args,ok=True):
    p=subprocess.run(cmd+args,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=45)
    print(p.stdout,flush=True)
    if ok:assert p.returncode==0,(p.returncode,p.stdout)
    else:assert p.returncode!=0
    return p.stdout
def count(path,rgb):
    with Image.open(path) as im:return sum(pixel==rgb for pixel in im.convert("RGB").getdata())
try:
    run(["--capture",str(fixtures/"page.html"),str(out/"local.png")])
    assert count(out/"local.png",(0,119,204))>=20000,"linked file stylesheet failed"
    run(["--capture",url,str(out/"refused.png")],False)
    start=len(requests)
    run(["--trusted-network","--capture",url,str(out/"http.png")])
    assert count(out/"http.png",(0,119,204))>=20000,"network stylesheet didn't paint"
    assert requests[start:]==["/page.html","/theme.css"],requests[start:]
    start=len(requests)
    run(["--trusted-network","--capture",url,str(out/"scroll.png"),"700"])
    assert count(out/"scroll.png",(245,166,35))>=20000,"scroll didn't reach orange box"
    assert requests[start:]==["/page.html","/theme.css"],f"reflow refetched: {requests[start:]}"
    hit=run(["--trusted-network","--hit",url,"10","8"])
    assert "next.html" in hit and "H01 LINK Some" in hit,hit
    # Test actual X11 shell using the same Stele chrome and Protolith event path.
    # Check the display before the GUI starts; Xvfb is launched with -noreset.
    subprocess.run(["xdotool","getdisplaygeometry"],check=True,timeout=5)
    with (out/"gui.log").open("wb") as log:
        proc=subprocess.Popen(cmd+["--trusted-network",url],env=env,stdout=log,stderr=subprocess.STDOUT)
        try:
            wid=None
            for _ in range(40):
                p=subprocess.run(["xdotool","search","--onlyvisible","--name","Stele / Weststar H01"],text=True,capture_output=True)
                if p.returncode==0:wid=p.stdout.split()[-1];break
                if proc.poll() is not None:raise RuntimeError(f"GUI exited with rc={proc.returncode}")
                time.sleep(.25)
            assert wid,"no X11 window"
            def wait_color(name,rgb):
                path=out/name
                for _ in range(25):
                    subprocess.run(["import","-window",wid,str(path)],check=True,timeout=5)
                    if count(path,rgb)>=20000:return
                    time.sleep(.25)
                raise AssertionError(f"{name} never contained {rgb}")
            wait_color("gui-first.png",(0,119,204))
            # Existing Stele top chrome occupies 28 pixels; determine height
            # using actual same chrome in headless probe? TOP_H = 28.
            subprocess.run(["xdotool","mousemove","--window",wid,"10","36","click","1"],check=True)
            wait_color("gui-next.png",(0,136,0))
            subprocess.run(["xdotool","mousemove","--window",wid,"12","12","click","1"],check=True)
            wait_color("gui-back.png",(0,119,204))
            # Focus the window, then inject real XTEST key events. Targeted
            # XSendEvent races with destruction of the window on Ctrl+Q
            # keydown (the subsequent keyup can fail with BadWindow).
            subprocess.run(["xdotool","windowfocus","--sync",wid],check=True,timeout=5)
            subprocess.run(["xdotool","key","ctrl+q"],check=True,timeout=5)
            proc.wait(timeout=10);assert proc.returncode==0
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
            log.flush()
            print("H01 GUI LOG:\n"+(out/"gui.log").read_text(errors="replace"),flush=True)
    (out/"http-requests.json").write_text(json.dumps(requests,indent=2))
    print("H01_PASS: local + HTTP + linked CSS + scroll/cache + Weststar hit + actual Protolith GUI link and Back",flush=True)
finally:server.shutdown()
