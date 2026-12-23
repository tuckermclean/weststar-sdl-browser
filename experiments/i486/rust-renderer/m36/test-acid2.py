"""Open Acid2 and use its same-document link in the i486 X11 browser."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import re
from runpy import run_path
import subprocess
import threading

from PIL import Image, ImageGrab

controls = run_path(str(Path(__file__).resolve().parent.parent /
                        'm28' / 'test-browser-controls.py'))
wait, xdo = controls['wait'], controls['xdo']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    parser.add_argument('fixture_dir', type=Path)
    parser.add_argument('reference', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    log = args.output / 'browser.log'
    anchor = re.compile(r'M19 ANCHOR #top y=(\d+)')
    requests = []

    class Handler(SimpleHTTPRequestHandler):
        def log_request(self, code='-', size='-'):
            requests.append((self.path, code))

    handler = partial(Handler, directory=str(args.fixture_dir))
    with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        url = f'http://127.0.0.1:{server.server_port}/acid2.html'
        try:
            with log.open('wb') as trace:
                process = subprocess.Popen(
                    ['qemu-i386', '-cpu', '486', str(args.binary.resolve()),
                     '--trusted-network', '--x11', url],
                    stdout=trace, stderr=trace, env=os.environ | {'M15_PROFILE': '1'})
                try:
                    wait(process, log, lambda: 'M18 FINAL_PRESENT_US' in log.read_text())
                    before = ImageGrab.grab().convert('RGB')
                    before.save(args.output / 'intro.png')
                    window = xdo('search', '--name', 'Stele / Weststar M13')
                    xdo('windowfocus', window)
                    # The first link is on the left of the first line at
                    # 800x480. The reference link wraps onto the second line.
                    assert any(p == (0, 0, 255) for p in
                               before.crop((90, 155, 160, 178)).getdata())
                    xdo('mousemove', 110, 166, 'click', 1)
                    wait(process, log, lambda: anchor.search(log.read_text()))
                    target = int(anchor.search(log.read_text())[1])
                    wait(process, log, lambda: f'M28 SCROLL_PRESENT y={target} ' in log.read_text())
                    after = ImageGrab.grab().convert('RGB')
                    after.save(args.output / 'after-link.png')
                    if (args.fixture_dir / 'reference.html').exists():
                        offset = log.stat().st_size
                        xdo('key', 'alt+Left')
                        wait(process, log, lambda: 'M28 SCROLL_PRESENT y=0 ' in
                             log.read_text()[offset:])
                        offset = log.stat().st_size
                        xdo('mousemove', 525, 166, 'click', 1)
                        wait(process, log, lambda: 'M18 FINAL_PRESENT_US' in
                             log.read_text()[offset:])
                        assert ('/reference.html', 200) in requests, requests
                finally:
                    process.terminate()
                    process.wait(timeout=5)
        finally:
            server.shutdown()
            worker.join()

    assert target > 2400, (target, 'the heading starts after a 100em margin')
    assert requests.count(('/acid2.html', 200)) == 1, requests
    assert any(pixel == (0, 0, 128) for pixel in after.crop((72, 65, 260, 114)).getdata())
    with Image.open(args.reference) as reference:
        expected = reference.convert('RGB')
    actual = after.crop((72, 136, 240, 304))
    assert actual.size == expected.size
    mismatches = [sum(a != b for a, b in zip(
        actual.crop((0, y, 168, y + 12)).getdata(),
        expected.crop((0, y, 168, y + 12)).getdata()))
        for y in range(0, 168, 12)]
    actual.save(args.output / 'face.png')
    print(f'Acid2 link scrolled to {target}px. Pixels differing per row of cells: {mismatches}')
    # The original rasterizer and the reading build break one set of triangle
    # edge ties differently. Allow one boundary pixel per scanline. The other
    # permitted difference is one channel step when compositing the eye PNG.
    for y in range(168):
        triangle_differences = 0
        for x in range(168):
            want, got = expected.getpixel((x, y)), actual.getpixel((x, y))
            if got == want:
                continue
            if 36 <= y < 60 and max(abs(a - b) for a, b in zip(want, got)) <= 1:
                continue
            if (72 <= y < 96 and 72 <= x < 96 and
                    got in (expected.getpixel((x - 1, y)), expected.getpixel((x + 1, y)),
                            expected.getpixel((x, y - 1)), expected.getpixel((x, y + 1)))):
                triangle_differences += 1
                continue
            raise AssertionError((x, y, want, got))
        assert triangle_differences <= 1, (y, triangle_differences)


if __name__ == '__main__':
    main()
