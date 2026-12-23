"""Exercise distant cached bands, Back, and live cache reclamation."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os
import re
from runpy import run_path
import subprocess
import threading
import time

from PIL import ImageChops, ImageGrab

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
    return f"""<!doctype html><style>
body {{ margin:0 }} a {{ position:absolute; display:block; width:100px; height:32px }}
section {{ height:480px; color:black }}
</style><a href="{link}">Open next page</a>{blocks}""".encode()


def main(binary, output):
    output.mkdir(parents=True, exist_ok=True)
    log = output / "memory.log"
    held = threading.Event()
    release = threading.Event()
    visits = 0

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            nonlocal visits
            if self.path == "/a":
                visits += 1
                if visits > 1:
                    held.set()
                    release.wait(10)
                data = make_page("A", "/b")
            else:
                data = make_page("B", "/a")
            self.send_response(200)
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

                def go_back(expected, cached):
                    held.clear()
                    release.clear()
                    after = log.stat().st_size
                    xdo("key", "alt+Left")
                    assert held.wait(8), log.read_text()
                    if cached:
                        assert "M33 BACK_PRESENT y=0 " in log.read_text()[after:]
                    else:
                        assert "M33 BACK_PRESENT" not in log.read_text()[after:]
                    assert not ImageChops.difference(expected, snapshot()).getbbox()
                    release.set()
                    settled(after)
                    assert not ImageChops.difference(start_screen, snapshot()).getbbox()

                open_b()
                go_back(start_screen, True)
                b_screen = open_b()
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
                go_back(b_screen, False)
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
            release.set()
    print("M33 PASS: multi-screen render cache, Back snapshot, pressure eviction, and cache recovery")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=lambda path: Path(path).resolve())
    parser.add_argument("output", type=lambda path: Path(path).resolve())
    args = parser.parse_args()
    main(args.binary, args.output)
