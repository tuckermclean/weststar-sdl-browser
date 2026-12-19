#!/usr/bin/env python3
"""Bounded one-browser loop; page-authored JavaScript disabled entirely."""
import argparse,json,threading,time
from functools import partial
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
CSP="default-src 'none'; script-src 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; object-src 'none'; frame-src 'none'; connect-src 'none'; base-uri 'none'; form-action 'none'"
TRACE=r"""() => {
 const props=["display","position","float","font-style","font-size","font-weight",
 "text-align","white-space","box-sizing","overflow-x","overflow-y","flex-direction",
 "align-items","justify-content","z-index","color","background-color","visibility",
 "width","height","min-width","max-width","line-height","grid-template-columns",
 "grid-template-rows","column-gap","row-gap"];
 const result=[];
 for(const el of document.querySelectorAll("[id]")){
   if(!el.id || new TextEncoder().encode(el.id).length>128)continue;
   const r=el.getBoundingClientRect(), st=getComputedStyle(el);
   const styles=Object.fromEntries(props.map(p=>[p,st.getPropertyValue(p)]));
   result.push({id:el.id,tag:el.localName,mode:el.getClientRects().length?"box":"none",
    rect:[r.x,r.y,r.width,r.height],style:styles,fragments:el.getClientRects().length});
   if(result.length>=128)break;
 }
 return result;
}"""

class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*a):pass
    def end_headers(self):
        self.send_header("Content-Security-Policy",CSP)
        super().end_headers()

def main(root,out,chromium=False):
    out.mkdir(exist_ok=True,parents=True)
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=str(root.resolve())))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    origin=f"http://127.0.0.1:{server.server_port}"
    rows=[]
    try:
        with sync_playwright() as pw:
            browser=(pw.chromium.launch(executable_path="/usr/bin/chromium",headless=True,args=["--no-sandbox"]) if chromium else pw.firefox.launch(headless=True,timeout=15000))
            (out/"reference-engine.txt").write_text(("Chromium development check" if chromium else "Firefox")+" "+browser.version+"\n")
            ctx=browser.new_context(viewport={"width":800,"height":480},device_scale_factor=1,java_script_enabled=False,color_scheme="light",locale="en-US",service_workers="block")
            ctx.route("**/*",lambda route: route.continue_() if route.request.url.startswith(origin+"/") or route.request.url.startswith("data:") else route.abort())
            page=ctx.new_page()
            for m in json.loads((root/"manifest.json").read_text()):
                if m.get("status")!="ready":continue
                key=m["id"];dest=out/key;dest.mkdir(exist_ok=True,parents=True)
                target=dest/"firefox.png";target.unlink(missing_ok=True)
                row=dict(case=key,engine="firefox",status="failed")
                start=time.monotonic()
                try:
                    resp=page.goto(f"{origin}/{key}/index.html",wait_until="load",timeout=8000)
                    if not resp or not resp.ok:raise RuntimeError("replay HTTP error")
                    page.screenshot(path=str(target),animations="disabled",timeout=8000)
                    if not key.endswith("--ref"):
                        # DevTools automation only. Page scripts remain disabled by
                        # both the context and the replay server's CSP.
                        trace=page.evaluate(TRACE)
                        (dest/"firefox-trace.json").write_text(json.dumps(trace,indent=2))
                    with Image.open(target) as im:
                        if im.size!=(800,480):raise RuntimeError("invalid image dimensions")
                    row["status"]="rendered"
                except Exception as exc:
                    row["error"]=str(exc)
                    try:page.close();page=ctx.new_page()
                    except Exception:pass
                row["host_elapsed_s"]=round(time.monotonic()-start,3)
                rows.append(row);print(json.dumps(row),flush=True)
                (out/"firefox-results.json").write_text(json.dumps(rows,indent=2))
            ctx.close();browser.close()
    finally:server.shutdown()

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("corpus",type=Path);p.add_argument("out",type=Path);p.add_argument("--chromium-dev",action="store_true")
    a=p.parse_args();main(a.corpus,a.out,a.chromium_dev)
