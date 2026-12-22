"""Exercise nowrap measurement and painting through the static i486 browser."""

import argparse
import csv
import functools
import http.server
import os
import shutil
import subprocess
import threading
from pathlib import Path

from PIL import Image, ImageChops


FIXTURE = """<!doctype html>
<meta charset="utf-8">
<style>
  body { margin: 0; font: 16px/24px Helvetica, sans-serif }
  p, pre { margin: 0 }
  .truncated { white-space: nowrap; overflow: hidden; text-overflow: ellipsis }
  .run { width: 32px; overflow-wrap: anywhere }
  .grid { display: grid; width: 280px; aspect-ratio: 2;
    grid-template-columns: 0px 1fr; grid-template-rows: repeat(2, minmax(min-content, 1fr)) }
  .tile { display: grid; min-width: 0; min-height: 0 }
  #after { width: 320px; height: 12px; background: #e02020 }
</style>
<div class="grid" id="grid">
  <div class="tile"><p class="truncated" id="zero">A description long enough
    to produce dozens of extra lines if the renderer wraps in a zero-width cell</p></div>
  <div class="tile"></div>
  <div class="tile"></div>
  <div class="tile"></div>
</div>
<div id="after"></div>
<p class="run truncated" id="narrow">One long sentence with several words.</p>
<pre class="run truncated" id="hard-break" style="white-space:pre">First long line
Second long line</pre>
<p class="run" id="wrapping">One long sentence with several words.</p>
"""


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


def capture(binary, url, output):
    trace = output.with_suffix(".tsv")
    result = subprocess.run(
        ["qemu-i386", "-cpu", "486", str(binary), "--trusted-network", "--capture", url, str(output)],
        env=os.environ | {"M23_LAYOUT_TRACE": str(trace)},
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120,
    )
    output.with_suffix(".log").write_bytes(result.stdout)
    result.check_returncode()
    with trace.open() as stream:
        # Split collapsed element boxes by id. Each fixture id has one principal box.
        geometry = {
            row["id"]: (float(row["y"]), float(row["h"]))
            for row in csv.DictReader(stream, delimiter="\t", quoting=csv.QUOTE_NONE)
            if row["id"]
        }
    with Image.open(output) as rendered:
        return rendered.convert("RGB").crop((0, 28, 800, 462)), geometry


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("corpus", "baseline", "candidate", "output"):
        parser.add_argument(name, type=lambda value: Path(value).resolve())
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    replay = args.output / "replay"
    replay.mkdir(exist_ok=True)
    (replay / "nowrap.html").write_text(FIXTURE)
    for case in ("simple", "wikipedia-486", "zen-214", "flex-grid"):
        shutil.copytree(args.corpus / case, replay / case, dirs_exist_ok=True)
    with http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(QuietHandler, directory=replay)
    ) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"
        try:
            _, before = capture(args.baseline, base + "/nowrap.html", args.output / "nowrap-before.png")
            screenshot, after = capture(args.candidate, base + "/nowrap.html", args.output / "nowrap-after.png")
            print("BASELINE", before)
            print("CANDIDATE", after)
            assert before["grid"][1] > 400 and before["narrow"][1] > 24, before
            assert after["grid"] == (0, 140) and after["after"] == (140, 12), after
            assert after["narrow"][1] == 24 and after["hard-break"][1] == 48, after
            assert after["wrapping"][1] == before["wrapping"][1] > 24, after
            assert screenshot.getpixel((20, 144)) == (224, 32, 32), "wrong painted grid boundary"
            for case in ("simple", "wikipedia-486", "zen-214", "flex-grid"):
                url = base + f"/{case}/index.html"
                old, _ = capture(args.baseline, url, args.output / f"{case}-before.png")
                new, _ = capture(args.candidate, url, args.output / f"{case}-after.png")
                difference = ImageChops.difference(old, new).getbbox()
                assert difference is None, (case, difference)
                print(f"PIXEL PARITY {case}", flush=True)
        finally:
            server.shutdown()


if __name__ == "__main__":
    main()
