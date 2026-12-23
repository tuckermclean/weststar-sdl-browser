"""Exercise distant cached bands, Back, and live cache reclamation."""
import argparse
from collections import Counter
from io import BytesIO
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os
import re
from runpy import run_path
import subprocess
import threading
import time

from PIL import Image, ImageChops, ImageGrab

open_browser = run_path(str(Path(__file__).with_name("test-startup.py")))["open_browser"]
VIEW = (0, 28, 800, 462)


def xdo(*args):
    return subprocess.check_output(["xdotool", *map(str, args)], text=True).strip()


def wait(process, log, condition):
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline and process.poll() is None:
        if result := condition():
            return result
        time.sleep(0.015)
    raise AssertionError(log.read_text())


def make_page(name, link):
    colors = ["#205b83", "#f2ab26", "#448843", "#9b514e", "#7b65a1"]
    if name == "B":
        colors.reverse()
    blocks = "".join(f'<section style="background:{color}">{name} {i}</section>'
                     for i, color in enumerate(colors))
    return f"""<!doctype html><link rel="stylesheet" href="/page.css"><style>
body {{ margin:0 }} a {{ position:absolute; display:block; width:100px; height:32px }}
section {{ height:480px; color:black }}
</style><a href="{link}">Open next page</a><img src="/mark.png" alt="Mark" width="32" height="32">{blocks}""".encode()


def main(binary, output):
    output.mkdir(parents=True, exist_ok=True)
    log = output / "memory.log"
    offline = threading.Event()
    requests = Counter()
    image = BytesIO()
    Image.new("RGB", (32, 32), (193, 62, 24)).save(image, "PNG")
    bodies = {
        "/a": ("text/html", make_page("A", "/b")),
        "/b": ("text/html", make_page("B", "/a")),
        "/page.css": ("text/css", b'@import "/mark.css";'),
        "/mark.css": ("text/css", b"img { position:absolute; top:8px; left:240px }"),
        "/mark.png": ("image/png", image.getvalue()),
    }

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            requests[self.path] += 1
            if offline.is_set():
                self.send_error(503)
                return
            kind, data = bodies[self.path]
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    meminfo = output / "meminfo"

    def available(kib, total=65536):
        temp = meminfo.with_suffix(".new")
        temp.write_text(f"MemTotal:          {total} kB\nMemAvailable:     {kib} kB\n")
        temp.replace(meminfo)

    available(30000)
    os.environ["M33_MEMINFO"] = str(meminfo)
    os.environ["M33_CACHE_KIB"] = "4096"
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with open_browser(binary, f"http://127.0.0.1:{server.server_port}/a", log) as process:
                def ready():
                    # Reload button becomes enabled only as navigation finishes.
                    return ImageGrab.grab().getpixel((60, 7)) == (200, 200, 200)

                def settled(after):
                    wait(process, log, lambda: "M18 FINAL_PRESENT_US" in log.read_text()[after:])
                    wait(process, log, ready)
                    wait(process, log, lambda: ImageGrab.grab().getpixel((251, 46)) == (193, 62, 24))

                def scroll(key, y):
                    start = log.stat().st_size
                    xdo("key", key)
                    wait(process, log, lambda: f"M28 SCROLL_PRESENT y={y} " in log.read_text()[start:])
                    return log.read_text()[start:]

                def snapshot():
                    return ImageGrab.grab().crop(VIEW)

                settled(0)
                window = xdo("search", "--name", "Stele / Weststar M13")
                xdo("windowfocus", window)
                start_screen = snapshot()
                for key, y in [("Page_Down", 480), ("Page_Down", 960), ("Page_Up", 480)]:
                    scroll(key, y)
                trace = scroll("Page_Up", 0)
                restored = re.search(r"M31 SCROLL_CACHE y=0 rows=(\d+)", trace)
                assert restored and int(restored[1]) > 217, trace
                assert not ImageChops.difference(start_screen, snapshot()).getbbox()

                def open_b():
                    after = log.stat().st_size
                    xdo("mousemove", "--window", window, 60, 40, "click", 1)
                    settled(after)
                    assert "M33 BACK_SAVE y=0 " in log.read_text()[after:]
                    return snapshot()

                def restore(key, expected, cached):
                    before = requests.copy()
                    offline.set()
                    after = log.stat().st_size
                    try:
                        xdo("key", key)
                        settled(after)
                        trace = log.read_text()[after:]
                        assert ("M33 BACK_PRESENT y=0 " in trace) == cached, trace
                        assert "M34 HISTORY_RESTORE" in trace, trace
                        assert trace.count("M34 ASSET_REUSE kind=1 ") >= 2, trace
                        assert "M34 ASSET_REUSE kind=2 " in trace, trace
                        assert requests == before, (before, requests)
                        assert not ImageChops.difference(expected, snapshot()).getbbox()
                    finally:
                        offline.clear()

                next_screen = open_b()
                restore("alt+Left", start_screen, True)
                restore("alt+Right", next_screen, False)
                restore("alt+Left", start_screen, True)
                open_b()
                scroll("Page_Down", 480)
                scroll("Page_Up", 0)
                wait(process, log, lambda: re.search(
                    r"M33 MEMORY .*rows=[1-9]\d* back=[1-9]\d*", log.read_text()))
                after = log.stat().st_size
                available(500)
                wait(process, log, lambda: re.search(
                    r"M33 MEMORY available_kib=500 budget=0 rows=0 back=0 evicted=[1-9]\d*",
                    log.read_text()[after:]))
                scroll("Page_Down", 480)
                trace = scroll("Page_Up", 0)
                assert "M14 SCROLL y=0 rows=434 " in trace, trace
                restore("alt+Left", start_screen, False)
                after = log.stat().st_size
                available(30000)
                wait(process, log, lambda: re.search(
                    r"M33 MEMORY available_kib=30000 budget=[1-9]", log.read_text()[after:]))
                scroll("Page_Down", 480)
                assert "M14 SCROLL y=0 rows=0 " in scroll("Page_Up", 0)
                # The i486 executable works with usize, including when the
                # host's /proc reports more than 4 GiB of memory.
                after = log.stat().st_size
                available(4206592, total=16777216)
                wait(process, log, lambda: re.search(
                    r"M33 MEMORY available_kib=4206592 budget=4194304 ", log.read_text()[after:]))
        finally:
            offline.clear()
    print("M34 PASS: offline Back and Forward with external CSS and images, pressure eviction, and cache recovery")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=lambda path: Path(path).resolve())
    parser.add_argument("output", type=lambda path: Path(path).resolve())
    args = parser.parse_args()
    main(args.binary, args.output)
