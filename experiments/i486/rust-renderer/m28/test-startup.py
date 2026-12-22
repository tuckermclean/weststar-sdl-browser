"""Verify X11 startup feedback and deferred images on a local page."""

import argparse
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import subprocess
import threading
import time

from PIL import Image, ImageGrab


PAGE_COLOR = (50, 160, 80)
VIEWPORT_Y = 28
PAGE = """<!doctype html><meta charset="utf-8">
<style>
body { margin: 0; background: white }
h1 { margin: 0; height: 44px; background: #32a050 }
img, .picture { display: block; width: 160px; height: 80px }
.picture { background: url(background.png) center / 100% 100% no-repeat }
.spacer { height: 800px }
</style>
<h1>Ready to read</h1>
"""


@contextmanager
def open_browser(binary, url, log_path):
    env = os.environ.copy()
    for name in ("M18_DEFER_IMAGES", "M25_VISIBLE_IMAGES", "M25_EAGER_IMAGES",
                 "M27_DEFER_BACKGROUNDS", "M27_EAGER_BACKGROUNDS", "M28_LEGACY_PRESENT"):
        env.pop(name, None)
    with log_path.open("wb") as log:
        process = subprocess.Popen(
            ["qemu-i386", "-cpu", "486", str(binary), "--trusted-network", "--x11", url],
            env=env, stdout=log, stderr=log,
        )
        try:
            yield process
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def wait_for_pixels(process, log_path, pixels):
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline and process.poll() is None:
        frame = ImageGrab.grab()
        if all(frame.getpixel((x, y + VIEWPORT_Y)) == color for (x, y), color in pixels):
            return frame
        time.sleep(0.025)
    raise AssertionError(f"missing window pixels {pixels}\n{log_path.read_text()}")


def verify_opening_message(binary, output):
    requested = threading.Event()
    release = threading.Event()
    log = output / "opening.log"

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            requested.set()
            if release.wait(15):
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(PAGE.encode())

        def log_message(self, *_args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/index.html"
            with open_browser(binary, url, log) as process:
                try:
                    assert requested.wait(8), log.read_text()
                    opening = wait_for_pixels(process, log, [((14, 14), (232, 241, 248))])
                    opening.save(output / "opening.png")
                finally:
                    release.set()
                wait_for_pixels(process, log, [((390, 14), PAGE_COLOR)])
        finally:
            server.shutdown()
            thread.join()


def verify_local_images(binary, output):
    local_page = output / "index.html"
    local_page.write_text(PAGE + """
<img width="160" height="80" src="visible.png">
<div class="picture"></div>
<div class="spacer"></div>
<img width="160" height="80" src="offscreen.png">
""")
    images = {
        "visible.png": (210, 30, 60),
        "background.png": (40, 80, 215),
        "offscreen.png": (75, 65, 35),
    }
    for name, color in images.items():
        Image.new("RGB", (90, 73), color).save(output / name)
    log = output / "local.log"
    with open_browser(binary, local_page.as_uri(), log) as process:
        painted = wait_for_pixels(process, log, [
            ((700, 10), PAGE_COLOR),
            ((80, 88), images["visible.png"]),
            ((80, 165), images["background.png"]),
        ])
        painted.save(output / "local.png")
        trace = log.read_text()
        before, marker, after = trace.partition("M18 FINAL")
        assert marker, trace
        for name in ("visible.png", "background.png"):
            assert not any(name in line for line in before.splitlines() if "M13 IMAGE" in line), trace
            assert any(name in line for line in after.splitlines() if "M13 IMAGE" in line), trace
        assert not any("offscreen.png" in line for line in trace.splitlines() if "M13 IMAGE" in line), trace


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    verify_opening_message(args.binary.resolve(), output)
    verify_local_images(args.binary.resolve(), output)
    print("M28 PASS: opening message while HTML is held and viewport-only file image loading")


if __name__ == "__main__":
    main()
