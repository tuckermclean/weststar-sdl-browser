"""Read the real X11 window while HTTP image responses are held."""

import argparse
import collections
import functools
import http.server
import os
from pathlib import Path
import re
import subprocess
import threading
import time

from PIL import Image, ImageChops, ImageGrab


PAGE = """<!doctype html><meta charset="utf-8">
<style>
body { margin:0; font:16px/24px Helvetica,sans-serif; background:white }
#top, #lower { height:24px; background:#32a050 }
#lower { background:#c07030 }
img, .picture { display:block; width:160px; height:80px }
.picture { background-size:100% 100%; background-repeat:no-repeat }
#first { background-image:url(first.png) }
#second { background-image:url(second.png) }
.spacer { height: 800px }
</style>
<div id="top">Text and layout should be ready even while the image is held.</div>
{first}
<div class="spacer"></div>
<div id="lower">The second image is below the fold.</div>
{second}
<div class="spacer"></div>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=lambda value: Path(value).resolve())
    parser.add_argument("output", type=lambda value: Path(value).resolve())
    parser.add_argument("--backgrounds", action="store_true")
    parser.add_argument("--damage", action="store_true")
    parser.add_argument("--effect-fallback", action="store_true")
    parser.add_argument("--viewport-scrollbar", action="store_true",
                        help="exclude the live vertical scrollbar from the headless pixel comparison")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    site = args.output / "site"
    site.mkdir(exist_ok=True)
    page = PAGE
    if args.effect_fallback:
        page = page.replace("</style>", "body { transform:translateX(0px) }\n</style>")
    for name in ("first", "second"):
        if args.backgrounds:
            image = f'<div class="picture" id="{name}"></div>'
        else:
            image = f'<img src="{name}.png" width="160" height="80" alt="{name.title()}">'
        page = page.replace("{" + name + "}", image)
    (site / "index.html").write_text(page)
    colors = {"first.png": (210, 30, 60), "second.png": (40, 80, 215)}
    for name, color in colors.items():
        # Deliberately differ from the specified display size.
        Image.new("RGB", (90, 73), color).save(site / name)
    gates = {name: threading.Event() for name in colors}
    seen = {name: threading.Event() for name in colors}
    requests = collections.Counter()
    request_lock = threading.Lock()

    class Handler(http.server.SimpleHTTPRequestHandler):
        def do_GET(self):
            name = self.path.removeprefix("/")
            with request_lock:
                requests[name] += 1
            if name in gates:
                seen[name].set()
                if not gates[name].wait(20):
                    self.send_error(504)
                    return
            super().do_GET()

        def log_message(self, *_args):
            pass

    launch = ["qemu-i386", "-cpu", "486", str(args.binary), "--trusted-network"]
    plain = os.environ.copy()
    for name in ("M18_DEFER_IMAGES", "M25_VISIBLE_IMAGES", "M27_DEFER_BACKGROUNDS"):
        plain.pop(name, None)
    deferred = plain | {"M25_VISIBLE_IMAGES": "1"}
    if args.backgrounds:
        deferred["M27_DEFER_BACKGROUNDS"] = "1"
    log_path = args.output / "x11.log"
    viewport = (0, 28, 800, 462)
    # This fixture only overflows vertically. The incremental browser overlays
    # its 11-pixel scrollbar on the right, which is absent from --capture.
    comparison = (0, 28, 789, 462) if args.viewport_scrollbar else viewport
    with http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(Handler, directory=site)
    ) as server, log_path.open("wb") as log:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        url = f"http://127.0.0.1:{server.server_port}/index.html"
        process = subprocess.Popen([*launch, "--x11", url],
                                   env=deferred,
                                   stdout=log, stderr=log)

        def wait_for(condition, label, seconds=8):
            deadline = time.monotonic() + seconds
            while time.monotonic() < deadline:
                if result := condition():
                    return result
                if process.poll() is not None:
                    break
                time.sleep(0.025)
            raise AssertionError(f"{label}\n{log_path.read_text()}")

        def screen_with_pixel(point, color):
            frame = ImageGrab.grab()
            return frame if frame.getpixel(point) == color else None

        try:
            assert seen["first.png"].wait(8), log_path.read_text()
            early = wait_for(lambda: screen_with_pixel((700, 36), (50, 160, 80)),
                             "text region is absent while the image is stalled")
            assert early.getpixel((90, 90)) != colors["first.png"]
            assert not seen["second.png"].is_set(), "requested an offscreen image"
            early.save(args.output / "before-first-image.png")

            tree = subprocess.check_output(["xwininfo", "-root", "-tree"], text=True)
            match = re.search(r'(0x[0-9a-f]+) "Stele / Weststar M13"', tree)
            assert match, tree
            window = match[1]
            subprocess.run(["xdotool", "windowfocus", window, "key", "Page_Down", "Page_Down"],
                           check=True, timeout=5)
            # The second image begins at document y=928. A 120px scroll up
            # from y=960 reveals both the second heading and the image.
            subprocess.run(["xdotool", "key", "Up", "Up"], check=True, timeout=5)
            scrolled = wait_for(lambda: screen_with_pixel((700, 100), (192, 112, 48)),
                                "scroll did not paint while the first request was blocked")
            assert scrolled.getpixel((90, 140)) != colors["second.png"]
            scrolled.save(args.output / "scrolled-while-first-image-blocked.png")
            assert not seen["second.png"].is_set(), "more than one image request was in flight"

            gates["first.png"].set()
            assert seen["second.png"].wait(8), log_path.read_text()
            gates["second.png"].set()
            wait_for(lambda: screen_with_pixel((90, 140), colors["second.png"]),
                     "the visible image did not repaint after its response")
            with request_lock:
                assert requests == {"index.html": 1, "first.png": 1, "second.png": 1}, requests
            trace = log_path.read_text()
            assert trace.count("M13 OPEN ") == 1, trace
            assert trace.count("M22 CASCADE_LAYOUT passes=1") == 1, trace
            if args.damage:
                bands = re.search(r"M28 PRESENT bands=(\d+)", trace)
                assert bands and int(bands[1]) > 1, trace
                updates = wait_for(
                    lambda: re.findall(r"M28 IMAGE_DAMAGE rows=(\d+)", log_path.read_text()),
                    "visible image did not use damage tracking",
                )
                rows = int(updates[-1])
                if args.effect_fallback:
                    assert rows == viewport[3] - viewport[1], log_path.read_text()
                else:
                    assert 0 < rows <= 256, log_path.read_text()

            eager_path = args.output / "eager-reference.png"
            subprocess.run([*launch, "--capture", url, str(eager_path), "840"],
                           env=plain, check=True, timeout=30)
            with Image.open(eager_path) as eager:
                reference = eager.convert("RGB").crop(comparison)

                def settled_frame():
                    frame = ImageGrab.grab()
                    difference = ImageChops.difference(frame.crop(comparison), reference)
                    return frame if difference.getbbox() is None else None

                final = wait_for(settled_frame, "repainted viewport differs from eager reference")
                final.save(args.output / "second-image-loaded.png")
            print("M25 PASS: first paint and scroll during stalled HTTP, one open, viewport-only requests, eager pixel parity")
        finally:
            for gate in gates.values():
                gate.set()
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            server.shutdown()


if __name__ == "__main__":
    main()
