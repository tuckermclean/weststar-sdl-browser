#!/usr/bin/env python3
"""Firefox reference of identical replay bytes; no external requests."""
import json, sys, threading
from functools import partial
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
from PIL import Image
root=Path(sys.argv[1]).resolve(); out=Path(sys.argv[2]).resolve()
out.mkdir(parents=True,exist_ok=True)
class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass
server=ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
origin=f"http://127.0.0.1:{server.server_port}"
rows=[]
with sync_playwright() as pw:
    browser=pw.firefox.launch(headless=True)
    (out/"firefox-version.txt").write_text(browser.version+"\n")
    for m in json.loads((root/"manifest.json").read_text()):
        if m["status"]!="ready":continue
        key=m["id"]; row=dict(case=key,engine="firefox",status="failed")
        dest=out/key; dest.mkdir(exist_ok=True)
        ctx=browser.new_context(viewport={"width":800,"height":480},device_scale_factor=1,java_script_enabled=False,color_scheme="light",locale="en-US",service_workers="block")
        ctx.route("**/*",lambda route: route.continue_() if route.request.url.startswith(origin+"/") or route.request.url.startswith("data:") else route.abort())
        try:
            page=ctx.new_page()
            loaded=[]; failed=[]
            page.on("response",lambda res: loaded.append({"url":res.url,"status":res.status,"kind":res.request.resource_type}))
            page.on("requestfailed",lambda req: failed.append({"url":req.url,"error":req.failure,"kind":req.resource_type}))
            page.goto(f"{origin}/{key}/index.html",wait_until="load",timeout=30000)
            page.evaluate("document.fonts.ready")
            page.screenshot(path=str(dest/"firefox.png"),timeout=30000,animations="disabled")
            with Image.open(dest/"firefox.png") as im: assert im.size==(800,480)
            row.update(status="rendered",responses=loaded,failed_requests=failed)
            if key=="smoke":
                with Image.open(dest/"firefox.png") as im:
                    im=im.convert("RGB")
                    row["asset_pixels"]=[im.getpixel((12,130))==(31,183,57),im.getpixel((12,162))==(135,40,171)]
        except Exception as exc: row["error"]=str(exc)
        finally: ctx.close()
        rows.append(row); print(json.dumps(row),flush=True)
    browser.close()
(out/"firefox-results.json").write_text(json.dumps(rows,indent=2))
server.shutdown()
