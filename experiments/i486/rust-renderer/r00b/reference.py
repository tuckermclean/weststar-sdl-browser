#!/usr/bin/env python3
"""Offline Firefox reference with a hard per-page process-tree deadline.

Browser automation needs JS execution for Playwright and font readiness.
Page-authored scripts cannot run: the replay server serves a restrictive CSP
and the browser routes all requests outside the loopback origin to abort.
"""
import json, os, signal, subprocess, sys, threading
from functools import partial
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from PIL import Image

CSP="default-src 'none'; script-src 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; object-src 'none'; frame-src 'none'; connect-src 'none'; base-uri 'none'; form-action 'none'"
def save(path,row):
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(row,indent=2));tmp.replace(path)

def one(root,out,key):
    from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
    dest=out/key;dest.mkdir(exist_ok=True,parents=True)
    result=dest/"firefox-result.json"
    row=dict(case=key,engine="firefox",status="failed")
    class Handler(SimpleHTTPRequestHandler):
        def log_message(self,*args):pass
        def end_headers(self):
            self.send_header("Content-Security-Policy",CSP)
            super().end_headers()
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=str(root)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    origin=f"http://127.0.0.1:{server.server_port}"
    try:
        print("R00B_REF",key,"launch",flush=True)
        with sync_playwright() as pw:
            browser=pw.firefox.launch(headless=True,timeout=12000)
            (out/"firefox-version.txt").write_text(browser.version+"\n")
            ctx=browser.new_context(viewport={"width":800,"height":480},device_scale_factor=1,java_script_enabled=True,color_scheme="light",locale="en-US",service_workers="block")
            ctx.set_default_timeout(10000)
            ctx.route("**/*",lambda route: route.continue_() if route.request.url.startswith(origin+"/") or route.request.url.startswith("data:") else route.abort())
            loaded=[];failed=[]
            page=ctx.new_page()
            page.on("response",lambda res: loaded.append({"url":res.url,"status":res.status,"kind":res.request.resource_type}))
            page.on("requestfailed",lambda req: failed.append({"url":req.url,"error":req.failure,"kind":req.resource_type}))
            try:
                print("R00B_REF",key,"navigate",flush=True)
                page.goto(f"{origin}/{key}/index.html",wait_until="load",timeout=20000)
                print("R00B_REF",key,"fonts",flush=True)
                # No unbounded page.evaluate(...Promise...) calls.
                try:page.wait_for_function("document.fonts.status === 'loaded'",timeout=4000,polling=100)
                except PlaywrightTimeout:row["font_wait"]="timed out; screenshot still attempted"
                print("R00B_REF",key,"screenshot",flush=True)
                page.screenshot(path=str(dest/"firefox.png"),timeout=15000,animations="disabled")
                with Image.open(dest/"firefox.png") as im:
                    im=im.convert("RGB")
                    if im.size!=(800,480):raise RuntimeError("incorrect dimensions")
                    if key=="smoke":
                        row["asset_pixels"]=[im.getpixel((12,130))==(31,183,57),im.getpixel((12,162))==(135,40,171)]
                row.update(status="rendered")
            except Exception as exc:row["error"]=str(exc)
            finally:
                row.update(responses=loaded,failed_requests=failed)
                # Persist before potentially stuck browser shutdown.
                save(result,row)
                print(json.dumps(row),flush=True)
                ctx.close()
                browser.close()
    except Exception as exc:
        if not result.exists():
            row["error"]=str(exc);save(result,row);print(json.dumps(row),flush=True)
    finally:server.shutdown()

def run(root,out):
    out.mkdir(exist_ok=True,parents=True)
    rows=[]
    for m in json.loads((root/"manifest.json").read_text()):
        if m["status"]!="ready":continue
        key=m["id"];dest=out/key;dest.mkdir(exist_ok=True)
        result=dest/"firefox-result.json";result.unlink(missing_ok=True)
        (dest/"firefox.png").unlink(missing_ok=True)
        proc=subprocess.Popen([sys.executable,__file__,str(root),str(out),"--case",key],start_new_session=True)
        timed_out=False
        try:proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            timed_out=True
            # Terminate the whole Playwright/Firefox process group.
            try:os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            proc.wait(timeout=5)
        if result.exists():
            row=json.loads(result.read_text())
            if timed_out:row["cleanup_timeout"]=True
        else:row=dict(case=key,engine="firefox",status="failed",error="60-second process deadline" if timed_out else f"reference process exited {proc.returncode} without result")
        rows.append(row)
        save(out/"firefox-results.json",rows)
        print("R00B_REF_RESULT",key,row["status"],row.get("error",""),flush=True)

if __name__=="__main__":
    root=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve()
    if len(sys.argv)>3 and sys.argv[3]=="--case":one(root,out,sys.argv[4])
    else:run(root,out)
