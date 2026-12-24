"""Compare the CD's exact browser binaries through QEMU user mode on one X server."""
import argparse
from functools import partial
import http.server
from io import BytesIO
import json
import os
from pathlib import Path
import statistics
import subprocess
import tempfile
import threading
import time

from PIL import Image, ImageGrab

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("results", type=Path)
parser.add_argument("--trials", type=int, default=3)
parser.add_argument("--weststar", type=Path)
parser.add_argument("--weststar-base", type=Path)
parser.add_argument("--warm", action="store_true")
parser.add_argument("--modes", nargs=2, default=("dillo", "weststar"))
parser.add_argument("--cases", nargs="+", default=("simple", "wikipedia-486", "zen-214", "flex-grid"))
args = parser.parse_args()
root = Path(__file__).resolve().parent / "cd-stage/weststar"
output = args.results.resolve()
output.mkdir(parents=True, exist_ok=True)
qemu = ["qemu-i386", "-cpu", "486"]
system = root / "dillo-root"
dillo = [*qemu, str(system / "lib/ld-musl-i386.so.1"), "--library-path",
         f"{system}/lib:{system}/usr/lib", str(system / "usr/bin/dillo"), "-f",
         "-g", "800x480+0+0"]
weststar = [*qemu, str(args.weststar or root / "stele-weststar"),
            "--trusted-network", "--x11"]
baseline = [*qemu, str(args.weststar_base or root / "stele-weststar-baseline"),
            "--trusted-network", "--x11"]
commands = dict(dillo=dillo, weststar=weststar, baseline=baseline)
cases = args.cases
target_rgb = (12, 87, 169)
target_png = BytesIO()
Image.new("RGB", (400, 210), target_rgb).save(target_png, format="PNG")
requests = []


class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/target.png":
            payload, content_type = target_png.getvalue(), "image/png"
        elif self.path.startswith("/start/") and self.path[7:] in cases:
            case = self.path[7:]
            payload = (f'<!doctype html><title>Ready</title><a href="/{case}/index.html">'
                       '<img src="/target.png" width="400" height="210" alt="Open"></a>').encode()
            content_type = "text/html"
        else:
            return super().do_GET()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_request(self, code="-", size="-"):
        requests.append((self.path, int(code)))

    def copyfile(self, source, output):
        try:
            super().copyfile(source, output)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def screenshot():
    return ImageGrab.grab(xdisplay=os.environ["DISPLAY"]).convert("RGB")


def content_area(frame):
    return frame.crop((8, 65, 755, 438))


def run(mode, case, trial, url):
    path = output / f"{case}-{mode}-{trial}"
    before = content_area(screenshot()).tobytes()
    request_start = len(requests)
    first = None
    last_changed = 0
    previous = before
    with tempfile.TemporaryDirectory(prefix="weststar-compare-") as home, path.with_suffix(".log").open("w") as log:
        env = dict(os.environ, HOME=home, XDG_CACHE_HOME=f"{home}/cache", LC_ALL="C")
        env.pop("M18_DEFER_IMAGES", None)
        env.pop("M25_VISIBLE_IMAGES", None)
        if mode != "dillo":
            env["M25_VISIBLE_IMAGES"] = "1"
        start = time.monotonic()
        initial_url = url.rsplit(f"/{case}/index.html", 1)[0] + f"/start/{case}" if args.warm else url
        process = subprocess.Popen([*commands[mode], initial_url], env=env,
                                   stdout=log, stderr=log)
        try:
            if args.warm:
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline and process.poll() is None:
                    frame = screenshot()
                    if frame.getpixel((75, 100)) == target_rgb and (
                            mode == "dillo" or "M18 FINAL_PRESENT_US" in path.with_suffix(".log").read_text()):
                        break
                    time.sleep(0.04)
                else:
                    raise RuntimeError(f"The launch link did not render: {path}.log")
                time.sleep(0.25)
                before = content_area(screenshot()).tobytes()
                previous = before
                request_start = len(requests)
                start = time.monotonic()
                subprocess.run(["xdotool", "mousemove", "75", "100", "click", "1"], check=True)
                subprocess.run(["xdotool", "mousemove", "797", "478"], check=True)
            while time.monotonic() - start < 40 and process.poll() is None:
                frame = screenshot()
                ms = (time.monotonic() - start) * 1000
                area = content_area(frame)
                content = area.tobytes()
                if content != previous:
                    last_changed = ms
                    previous = content
                if first is None and content != before and frame.getpixel((75, 100)) != target_rgb and (f"/{case}/index.html", 200) in requests[request_start:]:
                    colors = area.convert("L").histogram()
                    if sum(colors[:112]) > 100 and sum(n > 10 for n in colors) > 4:
                        first = ms
                        frame.save(path.with_name(path.name + "-first.png"))
                if first is not None and ms - last_changed > 700:
                    if mode != "dillo" and path.with_suffix(".log").read_text().count("M18 FINAL_PRESENT_US") <= int(args.warm):
                        time.sleep(0.025)
                        continue
                    frame.save(path.with_name(path.name + "-stable.png"))
                    return dict(mode=mode, case=case, trial=trial,
                                first_candidate_ms=round(first, 1),
                                last_visible_change_ms=round(last_changed, 1),
                                stable_observed_ms=round(ms, 1),
                                requests=requests[request_start:])
                time.sleep(0.025)
            frame = screenshot()
            frame.save(path.with_name(path.name + "-failed.png"))
            raise RuntimeError(f"No usable frame for {case} / {mode}. See {path}.log")
        finally:
            process.terminate()
            try:
                process.wait(4)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


with http.server.ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=root / "corpus")) as server:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    data = []
    try:
        for trial in range(args.trials):
            for case in cases:
                url = f"http://127.0.0.1:{server.server_port}/{case}/index.html"
                modes = args.modes if trial % 2 == 0 else args.modes[::-1]
                for mode in modes:
                    result = run(mode, case, trial + 1, url)
                    data.append(result)
                    (output / "trials.json").write_text(json.dumps(data, indent=2) + "\n")
                    print({k: v for k, v in result.items() if k != "requests"}, flush=True)
                    time.sleep(0.15)
    finally:
        server.shutdown()
