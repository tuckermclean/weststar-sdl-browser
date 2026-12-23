"""Verify X11 startup feedback and deferred images on a local page."""

import argparse
from io import BytesIO
from contextlib import contextmanager
import ctypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
import re
from pathlib import Path
import subprocess
import threading
import time

from PIL import Image, ImageChops, ImageGrab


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
                 "M27_DEFER_BACKGROUNDS", "M27_EAGER_BACKGROUNDS", "M28_LEGACY_PRESENT", "M30_EAGER_INTRINSIC"):
        env.pop(name, None)
    env["M15_PROFILE"] = "1"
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


def wait_for_pixels(process, log_path, pixels, ready=lambda: True):
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline and process.poll() is None:
        if ready():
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


def verify_window_manager_size(binary, output):
    """Hold the map request until a test window manager sets the actual size."""
    from ctypes import c_int, c_long, c_ulong, c_uint, c_void_p

    class MapRequest(ctypes.Structure):
        _fields_ = [("kind", c_int), ("serial", c_ulong), ("send_event", c_int),
                    ("display", c_void_p), ("parent", c_ulong), ("window", c_ulong)]

    class XEvent(ctypes.Union):
        _fields_ = [("request", MapRequest), ("pad", c_long * 24)]

    library = ctypes.CDLL("libX11.so.6")

    def xlib(name, result, *arguments):
        function = getattr(library, name)
        function.restype = result
        function.argtypes = arguments
        return function

    xopen = xlib("XOpenDisplay", c_void_p, ctypes.c_char_p)
    xclose = xlib("XCloseDisplay", c_int, c_void_p)
    root = xlib("XDefaultRootWindow", c_ulong, c_void_p)
    select = xlib("XSelectInput", c_int, c_void_p, c_ulong, c_long)
    sync = xlib("XSync", c_int, c_void_p, c_int)
    pending = xlib("XPending", c_int, c_void_p)
    next_event = xlib("XNextEvent", c_int, c_void_p, ctypes.POINTER(XEvent))
    resize = xlib("XResizeWindow", c_int, c_void_p, c_ulong, c_uint, c_uint)
    show = xlib("XMapWindow", c_int, c_void_p, c_ulong)

    requested = threading.Event()
    release = threading.Event()
    log = output / "managed.log"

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

    display = xopen(None)
    assert display, "could not open the X11 test display"
    try:
        select(display, root(display), 1 << 20)  # SubstructureRedirectMask
        sync(display, 0)
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                url = f"http://127.0.0.1:{server.server_port}/index.html"
                with open_browser(binary, url, log) as process:
                    deadline = time.monotonic() + 8
                    request = XEvent()
                    while time.monotonic() < deadline and process.poll() is None:
                        if pending(display):
                            next_event(display, ctypes.byref(request))
                            if request.request.kind == 20:  # MapRequest
                                break
                        time.sleep(0.01)
                    assert request.request.kind == 20, log.read_text()
                    assert not requested.wait(0.075), log.read_text()
                    window = request.request.window
                    resize(display, window, 680, 420)
                    show(display, window)
                    sync(display, 0)
                    assert requested.wait(8), log.read_text()
                    greeting = wait_for_pixels(process, log, [((14, 14), (232, 241, 248))])
                    greeting.save(output / "managed-opening.png")
                    release.set()
                    wait_for_pixels(process, log, [((390, 14), PAGE_COLOR)])
                    opens = [line for line in log.read_text().splitlines() if line.startswith("M13 OPEN ")]
                    assert opens == ["M13 OPEN 680x374"], opens
            finally:
                release.set()
                server.shutdown()
                thread.join()
    finally:
        xclose(display)


def verify_intrinsic_images(binary, output):
    log = output / "intrinsic.log"
    resources = {
        "first.png": ((120, 88), (200, 30, 65)),
        "second.png": ((85, 66), (30, 70, 210)),
    }
    gates = {name: threading.Event() for name in resources}
    requested = {name: threading.Event() for name in resources}
    body = """<!doctype html><meta charset="utf-8"><style>
body { margin:0; background:#fff }
h1 { margin:0; height:40px; background:#32a050 }
img { display:block }
main { container-type:inline-size }
footer { height:35px; background:#000 }
@container (min-width:700px) { footer { background:#c08020 } }
</style><h1>Read while images arrive</h1><main>
<img src="first.png" alt="First"><img src="second.png" alt="Second"><footer>After images</footer></main>"""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            name = self.path.removeprefix("/")
            if name == "index.html":
                content = body.encode()
                kind = "text/html"
            elif name in resources:
                requested[name].set()
                if not gates[name].wait(20):
                    self.send_error(504)
                    return
                stream = BytesIO()
                dimensions, color = resources[name]
                Image.new("RGB", dimensions, color).save(stream, format="PNG")
                content = stream.getvalue()
                kind = "image/png"
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def log_message(self, *_args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/index.html"
            with open_browser(binary, url, log) as process:
                assert requested["first.png"].wait(8), log.read_text()
                preview = wait_for_pixels(process, log, [((700, 10), PAGE_COLOR)])
                assert preview.getpixel((30, 50 + VIEWPORT_Y)) != resources["first.png"][1]
                preview.save(output / "intrinsic-preview.png")
                gates["first.png"].set()
                assert requested["second.png"].wait(8), log.read_text()
                first = wait_for_pixels(process, log, [((30, 50), resources["first.png"][1])])
                assert first.getpixel((30, 140 + VIEWPORT_Y)) != resources["second.png"][1]
                first.save(output / "intrinsic-first.png")
                gates["second.png"].set()
                settled = wait_for_pixels(process, log, [
                    ((30, 50), resources["first.png"][1]),
                    ((30, 140), resources["second.png"][1]),
                    ((700, 205), (192, 128, 32)),
                ], ready=lambda: log.read_text().count("M30 IMAGE_LAYOUT") == 2)
                settled.save(output / "intrinsic-settled.png")
                eager = output / "intrinsic-eager.png"
                with (output / "intrinsic-eager.log").open("wb") as reference_log:
                    subprocess.run(["qemu-i386", "-cpu", "486", str(binary), "--trusted-network",
                                    "--capture", url, str(eager)], check=True, timeout=15,
                                   stdout=reference_log, stderr=reference_log)
                document = (0, VIEWPORT_Y, 800, 462)
                with Image.open(eager) as reference:
                    difference = ImageChops.difference(reference.convert("RGB").crop(document),
                                                       settled.crop(document)).getbbox()
                assert difference is None, (difference, log.read_text())
        finally:
            for gate in gates.values():
                gate.set()
            server.shutdown()
            thread.join()


def verify_cached_image_scroll(binary, output, opacity, invalidate=False):
    """Reverse across a decoded image while another image is arriving."""
    label = "invalidate" if invalidate else ("effects" if opacity else "plain")
    log = output / f"cached-image-{label}.log"
    later_requested = threading.Event()
    release_later = threading.Event()
    effect = "opacity:.7" if opacity else ""
    body = f"""<!doctype html><style>
body {{ margin:0; background:white }}
img {{ width:160px; height:160px; display:block }}
#photo {{ {effect} }}
.spacer {{ height:170px }}
.tail {{ height:800px }}
</style><img id="photo" src="first.png" alt="First"><div class="spacer"></div>
<img src="later.png" alt="Later"><div class="tail"></div>"""
    colors = {"first.png": (180, 30, 45), "later.png": (30, 65, 205)}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            name = self.path.removeprefix("/")
            if name == "index.html":
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(body.encode())
            elif name in colors:
                if name == "later.png":
                    later_requested.set()
                    if not release_later.wait(20):
                        self.send_error(504)
                        return
                image = BytesIO()
                Image.new("RGB", (160, 160), colors[name]).save(image, "PNG")
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.end_headers()
                self.wfile.write(image.getvalue())
            else:
                self.send_error(404)

        def log_message(self, *_args):
            pass

    def wait_trace(process, test):
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline and process.poll() is None:
            if test(log.read_text()):
                return
            time.sleep(.02)
        raise AssertionError(log.read_text())

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/index.html"
            with open_browser(binary, url, log) as process:
                assert later_requested.wait(8), log.read_text()
                wait_trace(process, lambda trace: "M28 IMAGE_DAMAGE rows=" in trace)
                before = ImageGrab.grab().crop((0, VIEWPORT_Y, 800, VIEWPORT_Y + 60))
                window = subprocess.check_output(
                    ["xdotool", "search", "--name", "Stele / Weststar M13"], text=True
                ).strip()
                subprocess.run(["xdotool", "windowfocus", window], check=True)

                def scroll(key, y):
                    start = log.stat().st_size
                    subprocess.run(["xdotool", "key", key], check=True)
                    wait_trace(process, lambda trace: f"M28 SCROLL_PRESENT y={y} " in trace[start:])
                    return log.read_text()[start:]

                if invalidate:
                    # Move the pending placeholder offscreen, then let its
                    # replacement arrive before navigating back over it.
                    for y in range(60, 421, 60):
                        scroll("Down", y)
                    release_later.set()
                    wait_for_pixels(process, log, [((80, 30), colors["later.png"])])
                    trace = scroll("Up", 360)
                    rows = re.search(r"M14 SCROLL y=360 rows=(\d+)", trace)
                    assert rows and int(rows[1]) >= 30, trace
                    wait_for_pixels(process, log, [((80, 30), colors["later.png"])])
                    return

                scroll("Down", 60)
                pending_return = scroll("Up", 0)
                scroll("Down", 60)
                release_later.set()
                wait_for_pixels(process, log, [((80, 300), colors["later.png"])])
                completed_return = scroll("Up", 0)
                for trace in (pending_return, completed_return):
                    if opacity:
                        rows = re.search(r"M14 SCROLL y=0 rows=(\d+)", trace)
                        assert rows and int(rows[1]) >= 60, trace
                    else:
                        assert "M31 SCROLL_CACHE y=0 rows=60" in trace, trace
                after = ImageGrab.grab().crop((0, VIEWPORT_Y, 800, VIEWPORT_Y + 60))
                assert ImageChops.difference(before, after).getbbox() is None
        finally:
            release_later.set()
            server.shutdown()
            thread.join()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    verify_opening_message(args.binary.resolve(), output)
    verify_local_images(args.binary.resolve(), output)
    verify_intrinsic_images(args.binary.resolve(), output)
    verify_window_manager_size(args.binary.resolve(), output)
    verify_cached_image_scroll(args.binary.resolve(), output, False)
    verify_cached_image_scroll(args.binary.resolve(), output, True)
    verify_cached_image_scroll(args.binary.resolve(), output, False, invalidate=True)
    print("M28 PASS: opening feedback, managed startup size, and progressive image loading")


if __name__ == "__main__":
    main()
