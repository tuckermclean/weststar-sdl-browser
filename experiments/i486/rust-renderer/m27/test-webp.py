"""Check real browser output for WebP over HTTP using PNG controls."""
import functools
import http.server
from pathlib import Path
import subprocess
import sys
import threading

from PIL import Image, ImageChops


browser, output = map(Path, sys.argv[1:3])
site = output / "site"
site.mkdir(parents=True, exist_ok=True)
first = Image.new("RGB", (48, 40), (15, 127, 221))
second = Image.new("RGBA", (48, 40), (245, 30, 64, 138))
third = Image.new("RGB", (48, 40), (112, 212, 37))
animated_next = Image.new("RGB", (48, 40), (220, 180, 36))

first.save(site / "lossy.webp", "WEBP", quality=90)
second.save(site / "alpha.webp", "WEBP", lossless=True)
third.save(site / "animated.webp", "WEBP", lossless=True,
           save_all=True, append_images=[animated_next], duration=90)
Image.open(site / "lossy.webp").convert("RGB").save(site / "lossy.png")
second.save(site / "alpha.png")
third.save(site / "animated.png")
(site / "mislabelled.bin").write_bytes((site / "alpha.webp").read_bytes())
Image.new("RGB", (1025, 1025)).save(site / "oversize.webp", "WEBP", lossless=True)
(site / "broken.webp").write_bytes(b"RIFF\x0c\x00\x00\x00WEBPVP8L")
(site / "blank.bin").write_bytes(b"")

cases = ("lossy", "alpha", "animated", "mislabelled", "oversize", "broken")
references = ("lossy.png", "alpha.png", "animated.png", "alpha.png", "blank.bin", "blank.bin")
entries = [name + ".webp" if name != "mislabelled" else "mislabelled.bin" for name in cases]
for name, images in (("webp", entries), ("control", references)):
    markup = "".join(f'<img src="{image}" alt="fallback" width="48" height="40">' for image in images)
    (site / f"{name}.html").write_text(
        '<!doctype html><style>body{margin:0;background:#fff}img{width:48px;height:40px}</style>'
        + markup
    )


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


with http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(Handler, directory=site)) as server:
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        for name in ("webp", "control"):
            target = output / f"{name}.png"
            with (output / f"{name}.log").open("w") as log:
                subprocess.run(["qemu-i386", "-cpu", "486", str(browser.resolve()),
                                "--trusted-network", "--capture",
                                f"http://127.0.0.1:{server.server_port}/{name}.html", str(target)],
                                stdout=log, stderr=log, check=True, timeout=30)
    finally:
        server.shutdown()

log = (output / "webp.log").read_text()
for name in entries[:4]:
    if f"/{name} 48x40 " not in log:
        raise SystemExit(f"Browser did not decode {name}")
for name in entries[4:]:
    if f"/{name} " in log:
        raise SystemExit(f"Browser accepted {name}")
with Image.open(output / "webp.png") as actual, Image.open(output / "control.png") as expected:
    # The address bar differs, so compare the document viewport.
    region = (0, 28, 800, 462)
    difference = ImageChops.difference(actual.convert("RGB").crop(region),
                                       expected.convert("RGB").crop(region))
    if max(high for _, high in difference.getextrema()) > 3:
        difference.save(output / "difference.png")
        raise SystemExit("WebP pixels differ from the PNG controls")
print("PASS: lossy WebP, transparency, first animation frame, MIME sniffing and decode cap")
