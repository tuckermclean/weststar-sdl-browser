"""Compare the cold CSS critical path with and without one lookahead request."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import re
from runpy import run_path
import threading
import time

from PIL import ImageGrab

open_browser = run_path(str(Path(__file__).with_name("test-startup.py")))["open_browser"]
PAGE = b"""<!doctype html>
<link rel="stylesheet" href="/a.css"><link rel="stylesheet" href="/b.css">
<div>Ordered stylesheets</div>"""


def run(binary, output, serial):
    requests = []
    times = {}
    lock = threading.Lock()
    log = output / ("serial.log" if serial else "lookahead.log")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            with lock:
                requests.append(self.path)
                times[self.path] = [time.monotonic()]
            if self.path == "/":
                body = PAGE
                mime = "text/html"
            else:
                time.sleep(0.35)
                color = "#c02040" if self.path == "/a.css" else "#2828bf"
                body = ("body { margin: 0 } div { height: 80px; background: " + color + "}").encode()
                mime = "text/css"
            with lock:
                times[self.path].append(time.monotonic())
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    meminfo = output / "meminfo"
    meminfo.write_text("MemTotal: 1048576 kB\nMemAvailable: 900000 kB\n")
    os.environ["M33_MEMINFO"] = str(meminfo)
    if serial:
        os.environ["M34_CSS_SERIAL"] = "1"
    else:
        os.environ.pop("M34_CSS_SERIAL", None)
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with open_browser(binary, f"http://127.0.0.1:{server.server_port}/", log) as process:
                end = time.monotonic() + 10
                while time.monotonic() < end and process.poll() is None:
                    data = log.read_text()
                    first = re.search(r"M18 FIRST_PRESENT_US (\d+)", data)
                    if first and "M18 FINAL_PRESENT_US" in data:
                        assert ImageGrab.grab().getpixel((250, 60)) == (40, 40, 191), data
                        break
                    time.sleep(.02)
                else:
                    raise AssertionError(log.read_text())
        finally:
            server.shutdown()
    assert sorted(requests) == ["/", "/a.css", "/b.css"], requests
    a, b = times["/a.css"], times["/b.css"]
    overlapped = max(a[0], b[0]) < min(a[1], b[1])
    assert overlapped != serial, times
    return int(first[1])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=lambda path: Path(path).resolve())
    parser.add_argument("output", type=lambda path: Path(path).resolve())
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    baseline = run(args.binary, args.output, True)
    candidate = run(args.binary, args.output, False)
    print(f"M34 PASS: CSS requests overlapped with cascade order intact. First paint {baseline} → {candidate} µs")
