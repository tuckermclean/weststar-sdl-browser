"""Drive the i486 X11 browser against a local, interactive CGI fixture."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
import threading
import time
from urllib.parse import parse_qs

from PIL import ImageChops, ImageGrab
from runpy import run_path

open_browser = run_path(str(Path(__file__).with_name("test-startup.py")))["open_browser"]


HOME = b"""<!doctype html><style>
body { margin: 0; background: #f0f4f8 }
a { display: block; width: 140px; height: 34px; background: #8ab337 }
</style><a href="/held">Open page</a>"""
HELD = b"""<!doctype html><style>
body { margin: 0; background: #fcfcfc }
#edge { width: 1700px; height: 1250px; background: #194465 }
#target { position: relative; left: 1520px; top: 1080px; display: block;
width: 130px; height: 55px; background: #f0b617; color: black }
#scroller { position: absolute; top: 28px; left: 25px; width: 180px; height: 125px;
overflow: auto; background: #8d1731 }
#scroller div { width: 380px; height: 350px }
#scroller span { display: block; margin-top: 160px; height: 120px; background: #06c687 }
</style><div id="edge"><a id="target" href="/login">Login</a></div>
<div id="scroller"><div>Scroll inside<span></span></div></div>"""
LOGIN = b"""<!doctype html><style>
body { margin: 0; background: #e6f3fa }
form { padding: 20px }
label { display: block; margin: 8px 0; width: 400px }
</style>
<form action="/cgi/login" method="post">
<input type="hidden" name="token" value="A&B">
<label>User <input name="user" required autocomplete="username"></label>
<label>Pass <input name="pass" type="password" required></label>
<label><input name="remember" type="checkbox" value="yes">Remember</label>
<button name="submit" value="Sign in">Sign in</button>
</form>"""
DONE = b"""<!doctype html><style>body { background: #a9e9bc }</style><h1>Signed in</h1>"""


def xdo(*args):
    return subprocess.check_output(["xdotool", *map(str, args)], text=True).strip()


def wait(process, log, check, seconds=10):
    time_limit = time.monotonic() + seconds
    while time.monotonic() < time_limit and process.poll() is None:
        if check():
            return
        time.sleep(0.025)
    raise AssertionError(log.read_text())


def close_color(x, y, color):
    pixel = ImageGrab.grab().getpixel((x, y))
    return max(abs(a - b) for a, b in zip(pixel, color)) < 4


def main(binary, output, reading=False):
    output.mkdir(parents=True, exist_ok=True)
    log = output / "browser.log"
    requested = threading.Event()
    release = threading.Event()
    logged_in = threading.Event()
    requests = []
    submissions = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def reply(self, body, *headers, status=200):
            self.send_response(status)
            for name, value in headers:
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            requests.append(self.path)
            if self.path == "/held":
                requested.set()
                release.wait(12)
                self.reply(HELD)
            elif self.path == "/login":
                self.reply(LOGIN, ("Set-Cookie", "session=fixture; Path=/"))
            elif self.path == "/done" and "session=fixture" in self.headers.get("Cookie", ""):
                logged_in.set()
                self.reply(DONE)
            else:
                self.reply(HOME)

        def do_POST(self):
            posted = self.rfile.read(int(self.headers["Content-Length"]))
            submissions.append((self.path, self.headers.get("Cookie"), posted))
            self.reply(b"", ("Location", "/done"), status=303)

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/"
        try:
            with open_browser(binary, url, log) as process:
                wait(process, log, lambda: close_color(120, 42, (138, 179, 55)))
                wait(process, log, lambda: close_color(60, 7, (200, 200, 200)))
                window = xdo("search", "--name", "Stele / Weststar M13")
                xdo("windowfocus", window)
                xdo("mousemove", "--window", window, 100, 44, "click", 1)
                assert requested.wait(5), log.read_text()
                wait(process, log, lambda: close_color(8, 7, (212, 212, 212)))
                status_busy = ImageGrab.grab().crop((0, 462, 330, 480))
                xdo("key", "ctrl+l")
                wait(process, log, lambda: close_color(320, 10, (255, 255, 255)))
                before = ImageGrab.grab().crop((100, 0, 720, 28))
                xdo("type", "--delay", 1, "typing-during-fetch")
                wait(process, log, lambda: ImageChops.difference(
                    before, ImageGrab.grab().crop((100, 0, 720, 28))).getbbox())
                xdo("key", "Return", "F5", "alt+Left", "Escape")
                assert requests == ["/", "/held"], requests
                release.set()
                wait(process, log, lambda: close_color(400, 80, (25, 68, 101)))
                wait(process, log, lambda: not close_color(8, 7, (212, 212, 212)))
                assert ImageChops.difference(status_busy, ImageGrab.grab().crop((0, 462, 330, 480))).getbbox()
                assert requests == ["/", "/held"], requests

                # Wheel input stays in an overflow:auto block under the pointer.
                xdo("mousemove", "--window", window, 110, 95, "click", "--repeat", 3, 5)
                wait(process, log, lambda: close_color(170, 125, (6, 198, 135)))
                assert close_color(400, 80, (25, 68, 101))
                xdo("mousemove", "--window", window, 199, 62, "click", 1)
                wait(process, log, lambda: close_color(170, 125, (141, 23, 49)))
                wait(process, log, lambda: close_color(794, 48, (116, 116, 116)))
                assert close_color(35, 456, (116, 116, 116))

                for args in [("windowsize", window, 1120, 760), ("key", "ctrl+plus"), ("key", "ctrl+0")]:
                    start = log.stat().st_size
                    xdo(*args)
                    wait(process, log, lambda: "M28 SCROLL_PRESENT" in log.read_text()[start:])
                    assert "geometry=1120x714" in log.read_text()[start:]
                    scaled_geometry = args[-1] == "ctrl+plus" and not reading
                    color = (141, 23, 49) if scaled_geometry else (25, 68, 101)
                    assert close_color(230, 80, color)

                # Both viewport bars accept drags. Navigate the target
                # after panning both axes, proving hit coordinates agree.
                wait(process, log, lambda: close_color(35, 736, (116, 116, 116)))
                for start, end in [((30, 736), (1107, 736)), ((1114, 50), (1114, 727))]:
                    xdo("mousemove", "--window", window, *start, "mousedown", 1)
                    xdo("mousemove", "--window", window, *end)
                    time.sleep(0.06)
                    xdo("mouseup", 1)
                wait(process, log, lambda: close_color(970, 580, (240, 182, 23)))
                xdo("mousemove", "--window", window, 970, 580, "click", 1)
                wait(process, log, lambda: close_color(1010, 106, (230, 243, 250)))
                assert not close_color(1114, 50, (116, 116, 116))
                assert not close_color(35, 736, (116, 116, 116))

                # Enter in a text field uses the default submit button.
                xdo("key", "Tab")
                time.sleep(0.1)
                xdo("type", "--delay", 15, "a+b & c")
                xdo("key", "Tab")
                time.sleep(0.1)
                xdo("type", "--delay", 15, "p&+=/ ?")
                xdo("key", "Return")
                assert logged_in.wait(8), log.read_text()
                assert len(submissions) == 1, submissions
                path, cookie, body = submissions[0]
                assert path == "/cgi/login" and cookie == "session=fixture"
                assert parse_qs(body.decode()) == {
                    "token": ["A&B"], "user": ["a+b & c"], "pass": ["p&+=/ ?"],
                    "submit": ["Sign in"],
                }
                wait(process, log, lambda: close_color(1010, 106, (169, 233, 188)))
                wait(process, log, lambda: not close_color(8, 7, (212, 212, 212)))
                xdo("key", "alt+Left")
                wait(process, log, lambda: close_color(1010, 106, (230, 243, 250)))
                wait(process, log, lambda: not close_color(8, 7, (212, 212, 212)))
                xdo("key", "alt+Right")
                wait(process, log, lambda: close_color(1010, 106, (169, 233, 188)))
                assert len(submissions) == 1
        finally:
            release.set()
    print("Verified live X11 chrome, navigation gate, overflow, resize, zoom and CGI login")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=lambda path: Path(path).resolve())
    parser.add_argument("output", type=Path)
    parser.add_argument("--reading", action="store_true", help="expect font-led zoom")
    args = parser.parse_args()
    main(args.binary, args.output, args.reading)
