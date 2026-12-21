"""Host calibration only. Dillo 3.3.0 navigation from blank, actual X screenshots."""
import argparse
import functools
import http.server
import json
import os
import statistics
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from PIL import Image, ImageChops, ImageGrab

parser = argparse.ArgumentParser()
parser.add_argument("corpus", type=Path)
parser.add_argument("prefix", type=Path)
parser.add_argument("results", type=Path)
parser.add_argument("--trials", type=int, default=3)
args = parser.parse_args()
args.results.mkdir(parents=True, exist_ok=True)
args.corpus = args.corpus.resolve()
args.prefix = args.prefix.resolve()
cases = ("simple", "wikipedia-486", "zen-214", "flex-grid")
requests = []
class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def log_request(self, code="-", size="-"):
        requests.append({"path": self.path, "code": str(code), "size": size, "ns": time.monotonic_ns()})
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=args.corpus))
threading.Thread(target=server.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{server.server_port}"
def shot():
    return ImageGrab.grab(xdisplay=os.environ["DISPLAY"]).convert("RGB")
def roi(im):
    # Scrollbar and window-edge exclude; document dimensions recorded separately.
    return im.crop((3, 3, 778, 477))
def changed(a, b):
    # Require a nontrivial region; a single cursor or UI pixel is not first paint.
    d = ImageChops.difference(roi(a), roi(b)).convert("L")
    return sum(d.histogram()[15:])
def rss(pid):
    try:
        s = Path(f"/proc/{pid}/status").read_text()
        return {l.split(":")[0]: int(l.split()[1]) for l in s.splitlines() if l.startswith(("VmRSS:", "VmHWM:"))}
    except FileNotFoundError:
        return {}
def until(fn, seconds=12):
    deadline = time.monotonic()+seconds
    while time.monotonic()<deadline:
        if fn(): return
        time.sleep(.025)
    raise TimeoutError("Dillo control socket did not reach expected state")
rows = []
for trial in range(1, args.trials+1):
    for case in cases:
        tag = f"{case}-{trial}"
        log = args.results / f"{tag}.log"
        start_requests = len(requests)
        with tempfile.TemporaryDirectory(prefix="m12-home-") as home, log.open("w") as fp:
            env = dict(os.environ, HOME=home, PATH=f"{args.prefix}/bin:"+os.environ["PATH"])
            env.pop("http_proxy",None)
            env.pop("HTTP_PROXY",None)
            p = subprocess.Popen([str(args.prefix/"bin/dillo"), "-f", "-g", "800x480+0+0", base+"/blank/index.html"], env=env, stdout=fp, stderr=fp, start_new_session=True)
            env["DILLO_PID"] = str(p.pid)
            def ctl(*cmd):
                return subprocess.run([str(args.prefix/"bin/dilloc"), *cmd], env=env, capture_output=True, text=True, timeout=2)
            try:
                until(lambda: ctl("ping").returncode==0 and ctl("ready").returncode==0 and "/blank/index.html" in ctl("url").stdout)
                time.sleep(.2)
                blank = shot()
                assert blank.size == (800, 480)
                blank.save(args.results/f"{tag}-blank.png")
                subprocess.run(["xdotool","mousemove","799","479"],check=True)
                url = base+f"/{case}/index.html"
                t0 = time.monotonic_ns()
                nav = subprocess.Popen([str(args.prefix/"bin/dilloc"), "open", url], env=env, stdout=fp, stderr=fp)
                first = previous = stable = ready_at = None
                previous_ms = last_change = 0
                samples = []
                deadline = time.monotonic()+30
                while time.monotonic() < deadline:
                    im = shot()
                    ms = (time.monotonic_ns()-t0)/1e6
                    delta = changed(blank, im)
                    if first is None and delta >= 300:
                        first = [previous_ms, ms]
                        im.save(args.results/f"{tag}-first.png")
                    if previous is None or changed(previous, im) > 15:
                        last_change = ms
                    previous = im
                    previous_ms = ms
                    samples.append([round(ms,3), delta])
                    if first is not None and nav.poll()==0 and ctl("ready").returncode==0 and f"/{case}/index.html" in ctl("url").stdout:
                        if ready_at is None: ready_at = (time.monotonic_ns()-t0)/1e6
                        if ms-last_change>=250:
                            stable=ms
                            break
                    time.sleep(.02)
                if stable is None:
                    raise TimeoutError(f"{tag}: no content paint and ready/stable pair")
                im.save(args.results/f"{tag}-final.png")
                mem=rss(p.pid)
                # Click in browser to focus (without navigating); wheel/page-down from here.
                window = subprocess.run(["xdotool", "search", "--onlyvisible", "--pid", str(p.pid)],capture_output=True,text=True).stdout.splitlines()
                if not window:
                    window = subprocess.run(["xdotool","search","--onlyvisible","--class","dillo"],capture_output=True,text=True).stdout.splitlines()
                if window:
                    subprocess.run(["xdotool","windowfocus",window[-1]],check=False)
                else:
                    subprocess.run(["xdotool","mousemove","400","300","click","1"],check=True)
                baseline = shot()
                st=time.monotonic_ns()
                subprocess.run(["xdotool","key","Page_Down"],check=True)
                scroll = None
                deadline=time.monotonic()+4
                last=0
                while time.monotonic()<deadline:
                    sc=shot()
                    elapsed=(time.monotonic_ns()-st)/1e6
                    if changed(baseline,sc)>=300:
                        scroll=[last,elapsed]
                        sc.save(args.results/f"{tag}-scroll.png")
                        break
                    last=elapsed
                    time.sleep(.02)
                requested=requests[start_requests:]
                if not any(x["path"]==f"/{case}/index.html" and x["code"]=="200" for x in requested):
                    raise RuntimeError(f"Missing successful source request for {case}")
                row=dict(case=case,trial=trial,first_changed_document_region_interval_ms=first,
                         ready_observed_ms=ready_at,stable_observed_ms=stable,
                         scroll_changed_interval_ms=scroll,process_memory_kib=mem,
                         request_log=requested,frame_samples=samples)
                rows.append(row)
                print("M12_TRIAL",json.dumps({k:v for k,v in row.items() if k not in ("request_log","frame_samples")}),flush=True)
                (args.results/"host-measurements.json").write_text(json.dumps(rows,indent=2))
            finally:
                import signal
                try: os.killpg(p.pid, signal.SIGTERM)
                except ProcessLookupError: pass
                try: p.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    os.killpg(p.pid,signal.SIGKILL); p.wait()
# Chromium is an appearance reference only, not another performance contestant.
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b=pw.chromium.launch(headless=True,args=["--no-sandbox"])
    ctx=b.new_context(viewport={"width":800,"height":480},device_scale_factor=1,java_script_enabled=False)
    ctx.route("**/*",lambda route: route.continue_() if route.request.url.startswith(base+"/") else route.abort())
    for case in cases:
        page=ctx.new_page()
        page.goto(base+f"/{case}/index.html",wait_until="load",timeout=30000)
        page.screenshot(path=args.results/f"{case}-chromium.png",animations="disabled")
        page.close()
    b.close()
lines=["# M12 native Dillo calibration (host timing only)","", "| Case | Median first visible change upper bound (ms) | Median ready (ms) | Median peak browser RSS (KiB) | Scroll responses |","|---|---:|---:|---:|---:|"]
for case in cases:
    rs=[r for r in rows if r["case"]==case]
    lines.append(f"| {case} | {statistics.median(r['first_changed_document_region_interval_ms'][1] for r in rs):.1f} | {statistics.median(r['ready_observed_ms'] for r in rs):.1f} | {statistics.median(r['process_memory_kib']['VmHWM'] for r in rs):.0f} | {sum(r['scroll_changed_interval_ms'] is not None for r in rs)}/{len(rs)} |")
lines += ["","First changed region is a machine-readable candidate, not a verified readable-content stamp. Review first PNGs for error pages and actual content. Scroll misses are recorded, not silently removed. Browser RSS excludes Xvfb, helpers and cache. Chromium reference uses JS off and the same replay URLs. These times do not model a 486."]
(args.results/"host-summary.md").write_text("\n".join(lines)+"\n")
print("\n".join(lines))
server.shutdown()
