"""Measure first visible content on one local HTTP fixture with delayed CSS."""
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time
from urllib.request import urlopen

import websocket

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "evidence-v25-native"
OUT.mkdir(exist_ok=True)
DELAY = 0.35


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        if self.path == "/":
            content = (b'<!doctype html><link rel="stylesheet" href="/a.css">'
                       b'<link rel="stylesheet" href="/b.css"><p>Native loading comparison</p>')
            mime = "text/html"
        elif self.path in ("/a.css", "/b.css"):
            time.sleep(DELAY)
            content = b"p { color: black; background: #66aade; font-size: 30px }"
            mime = "text/css"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


def poll(check, seconds=15):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        result = check()
        if result:
            return result
        time.sleep(0.02)
    raise RuntimeError("timed out waiting for first content")


def stele(binary, url, serial):
    env = os.environ | {"M15_PROFILE": "1"}
    if serial:
        env["M34_CSS_SERIAL"] = "1"
    else:
        env.pop("M34_CSS_SERIAL", None)
    path = OUT / ("serial.log" if serial else "parallel.log")
    with path.open("wb") as trace:
        proc = subprocess.Popen([str(binary), "--trusted-network", "--x11", url], env=env,
                                stdout=trace, stderr=trace)
        try:
            match = poll(lambda: re.search(r"M18 FIRST_PRESENT_US (\d+)", path.read_text()))
            return float(match[1]) / 1000
        finally:
            proc.terminate()
            proc.wait(timeout=5)


def chromium(url, profile):
    with (OUT / "chromium.log").open("wb") as trace:
        proc = subprocess.Popen(
            ["chromium", "--headless", "--disable-background-networking", "--disable-sync",
             "--disable-extensions", "--no-first-run", "--no-default-browser-check",
             "--remote-debugging-port=0", f"--user-data-dir={profile}", "about:blank"],
            stdout=trace, stderr=trace)
        try:
            portfile = profile / "DevToolsActivePort"
            poll(portfile.is_file)
            port = portfile.read_text().splitlines()[0]
            targets = json.load(urlopen(f"http://127.0.0.1:{port}/json/list", timeout=2))
            page = next(target for target in targets if target["type"] == "page")
            with closing(websocket.create_connection(page["webSocketDebuggerUrl"], timeout=5,
                                                     suppress_origin=True)) as ws:
                number = 0

                def command(method, params):
                    nonlocal number
                    number += 1
                    ws.send(json.dumps({"id": number, "method": method, "params": params}))
                    while True:
                        reply = json.loads(ws.recv())
                        if reply.get("id") == number:
                            return reply["result"]

                command("Page.navigate", {"url": url})

                def fcp():
                    return command("Runtime.evaluate", {
                        "expression": "performance.getEntriesByName('first-contentful-paint')[0]?.startTime",
                        "returnByValue": True,
                    })["result"].get("value")
                result = poll(fcp)
                ws.send(json.dumps({"id": number + 1, "method": "Browser.close"}))
                return result
        finally:
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.terminate()
                proc.wait(timeout=5)


if __name__ == "__main__":
    import tempfile
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://{server.server_address[0]}:{server.server_port}/"
        binary = Path(sys.argv[1]).resolve()
        print("native Weststar serial ms", round(stele(binary, url, True)), flush=True)
        print("native Weststar lookahead ms", round(stele(binary, url, False)), flush=True)
        with tempfile.TemporaryDirectory(prefix="weststar-v25-chromium-", dir=OUT) as profile:
            print("native Chromium FCP ms", round(chromium(url, Path(profile))), flush=True)
