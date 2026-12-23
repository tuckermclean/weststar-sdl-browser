"""Exercise text zoom and the hard-edge SVG path in the actual i486 binary."""
from pathlib import Path
from runpy import run_path
import os
import re
import subprocess
import sys

from PIL import Image, ImageChops, ImageGrab

from fixtures import generate, generate_breakpoints

M28 = Path(__file__).resolve().parent.parent / 'm28'
controls = run_path(str(M28 / 'test-browser-controls.py'))
wait, xdo = controls['wait'], controls['xdo']


def verify_bars(frame, widths, zoom=100):
    green = (51, 119, 85)
    for top, width in zip(range(0, 100, 20), widths):
        y = 28 + int((top + 5) * zoom / 100)
        assert frame.getpixel((width - 1, y)) == green, (y, width)
        assert frame.getpixel((width, y)) != green, (y, width)


def verify_images(frame, zoom):
    factor = zoom / 100
    colors = {(255, 0, 0), (0, 0, 255)}
    positions = (0, 132, 154, 196, 248, 290, 348, 415)
    widths = (96, 4, 24, 32, 24, 32, 50, 24)
    y = 28 + int(101 * factor)
    for x, width in zip(positions, widths):
        right = (x + width) * factor
        assert frame.getpixel((round(right) - 2, y)) in colors, (zoom, x, width)
        assert frame.getpixel((round(right) + 1, y)) == frame.getpixel((700, y))
    for y in range(28 + int(103 * factor), 28 + int(126 * factor)):
        assert set(frame.crop((1, y, int(96 * factor) - 1, y + 1)).getdata()) == colors


def verify_text(frame, zoom=100):
    for color, top, bottom in [((40, 53, 130), 140, 190), ((100, 48, 114), 190, 242)]:
        y0, y1 = (28 + int(y * zoom / 100) for y in (top, bottom))
        glyphs = frame.crop((0, y0, 440, y1))
        assert any(pixel == color for pixel in glyphs.getdata())
        assert any(sum(glyphs.getpixel((x, y)) == color for x in range(glyphs.width)) > 80
                   for y in range(glyphs.height)), 'missing decoration span'
        assert set(glyphs.getdata()) <= {frame.getpixel((700, y0)), color}, 'text contains smoothed edges'


def reading(binary, output):
    log = output / 'reading.log'
    env = os.environ | {'M15_PROFILE': '1', 'M17_STATS': '1', 'M25_EAGER_IMAGES': '1'}
    url = (output / 'reading.html').as_uri()
    with log.open('wb') as trace:
        process = subprocess.Popen(['qemu-i386', '-cpu', '486', str(binary), '--x11', url],
                                   stdout=trace, stderr=trace, env=env)
        try:
            wait(process, log, lambda: 'M18 FINAL_PRESENT_US' in log.read_text())
            before = ImageGrab.grab().convert('RGB')
            before.save(output / 'reading-100.png')
            verify_bars(before, (160, 140, 100, 160, 160))
            verify_images(before, 100)
            verify_text(before)
            window = xdo('search', '--name', 'Stele / Weststar M13')
            xdo('windowfocus', window)

            def change(key):
                start = log.stat().st_size
                xdo('key', key)
                wait(process, log, lambda: 'M28 SCROLL_PRESENT y=0' in log.read_text()[start:])
                return ImageGrab.grab().convert('RGB')

            after = change('ctrl+plus')
            after.save(output / 'reading-125.png')
            # Fixed and font-relative lengths enter device coordinates once.
            verify_bars(after, (200, 175, 125, 200, 200), 125)
            verify_images(after, 125)
            verify_text(after, 125)
            reset = change('ctrl+0')
            assert ImageChops.difference(before.crop((0, 28, 780, 465)),
                                         reset.crop((0, 28, 780, 465))).getbbox() is None
            assert re.search(r'M17 TEXT blit=[1-9]', log.read_text())
        finally:
            process.terminate()
            process.wait(timeout=5)


def anchor(binary, output):
    fixture = output / 'anchor.html'
    prose = '\n'.join(f'Line {i} of the paragraph' for i in range(110))
    fixture.write_text('''<!doctype html><style>
        body { margin:0 } p { margin:0; width:420px; line-height:20px; white-space:pre }
        #lead { height:320px }
        #mark { height:80px; background:#337755 }
        #stripe { position:fixed; top:0; left:0; width:100%; height:20px;
                  background:#942b5c; z-index:2 }
        </style><div id=lead></div><div id=mark>Reading position</div>
        <div id=stripe>Fixed header</div>''' + f'<p>{prose}</p>')
    log = output / 'anchor.log'
    with log.open('wb') as trace:
        process = subprocess.Popen(['qemu-i386', '-cpu', '486', str(binary), '--x11',
                                    fixture.as_uri() + '#mark'], stdout=trace, stderr=trace,
                                    env=os.environ | {'M15_PROFILE': '1'})
        try:
            wait(process, log, lambda: 'M18 FINAL_PRESENT_US' in log.read_text())
            assert ImageGrab.grab().getpixel((300, 56)) == (51, 119, 85)
            window = xdo('search', '--name', 'Stele / Weststar M13')
            xdo('windowfocus', window)

            def change(key):
                start = log.stat().st_size
                xdo('key', key)
                wait(process, log, lambda: 'M28 SCROLL_PRESENT' in log.read_text()[start:])
                changed = log.read_text()[start:]
                return int(re.search(r'M28 SCROLL_PRESENT y=(\d+)', changed)[1])

            before = change('Page_Down')
            assert 700 <= before <= 1000, before
            after = change('ctrl+plus')
            # The prelude and the 20px line height both scale with the text.
            expected = round(before * 1.25)
            assert abs(after - expected) <= 12, (before, after, expected)
            reset = change('ctrl+0')
            assert abs(reset - before) <= 5, (before, reset)
        finally:
            process.terminate()
            process.wait(timeout=5)


def breakpoints(binary, output):
    generate_breakpoints(output)
    log = output / 'breakpoints.log'
    page = (output / 'breakpoints.html').as_uri()
    normal, matched = (148, 57, 75), (51, 119, 85)
    sets = (
        ({9, 10}, {5}),
        ({0, 1, 2, 3, 4, 6, 7, 8, 9, 10}, {0, 1, 2, 5}),
        ({0, 1, 3, 4, 6, 7, 8, 9, 10}, {0, 1, 3, 4, 5}),
    )
    with log.open('wb') as trace:
        process = subprocess.Popen(['qemu-i386', '-cpu', '486', str(binary), '--x11', page],
                                   stdout=trace, stderr=trace, env=os.environ | {
                                       'M15_PROFILE': '1', 'M25_EAGER_IMAGES': '1',
                                   })
        try:
            wait(process, log, lambda: 'M18 FINAL_PRESENT_US' in log.read_text())
            window = xdo('search', '--name', 'Stele / Weststar M13')
            xdo('windowfocus', window)

            def check(zoom):
                viewport, container = sets[(zoom - 100) // 25]
                frame = ImageGrab.grab().convert('RGB')
                frame.save(output / f'breakpoints-{zoom}.png')
                for left, count, matches in [(0, 11, viewport), (400, 6, container)]:
                    for row in range(count):
                        y = 28 + int((row * 12 + 4) * zoom / 100)
                        value = frame.getpixel((left + 5, y))
                        assert value == (matched if row in matches else normal), (zoom, left, row, value)
                y = 28 + int(64 * zoom / 100)
                vw_row = frame.getpixel((5, y))
                assert frame.getpixel((159, y)) == vw_row
                assert frame.getpixel((160, y)) != vw_row
                y = 28 + int(212 * zoom / 100)
                assert frame.getpixel((12, y)) == ((0, 0, 255) if zoom == 100 else (255, 0, 0))

            def change(key, zoom):
                start = log.stat().st_size
                xdo('key', key)
                wait(process, log, lambda: 'M28 SCROLL_PRESENT y=0' in log.read_text()[start:])
                check(zoom)

            check(100)
            change('ctrl+plus', 125)
            change('ctrl+plus', 150)
            change('ctrl+0', 100)
        finally:
            process.terminate()
            process.wait(timeout=5)


def svg(binary, output):
    # A controlled triangle tests pixel-center winding, the diagonal and the
    # clip mask separately from the gradient-heavy performance fixture.
    fixture = output / 'edges.html'
    fixture.write_text('''<!doctype html><style>body{margin:0}</style>
    <svg width="64" height="64" viewBox="0 0 64 64">
    <defs><clipPath id="c"><path d="M1 1H60V58Z"/></clipPath></defs>
    <path fill="red" clip-path="url(#c)" fill-rule="evenodd"
          d="M0 0H62V60H0Z M38 12H48V22H38Z"/>
    </svg>''')
    images = []
    for name, environment in [('hard', {}), ('smooth', {'M35_SVG_AA': '1'})]:
        path = output / f'{name}.png'
        env = os.environ | environment | {'M35_SVG_PROFILE': '1'}
        result = subprocess.run(['qemu-i386', '-cpu', '486', str(binary),
                                '--capture', fixture.as_uri(), str(path)],
                                capture_output=True, text=True, check=True, env=env)
        (output / f'{name}.log').write_text(result.stderr)
        images.append(Image.open(path).convert('RGB').crop((0, 28, 64, 92)))
    hard, smooth = images
    red, white = (255, 0, 0), hard.getpixel((63, 63))
    assert set(hard.getdata()) == {red, white}
    assert len(set(smooth.getdata())) > 2
    for image in images:
        assert image.getpixel((50, 6)) == red
        assert image.getpixel((42, 17)) == white
        assert image.getpixel((6, 50)) == white


if __name__ == '__main__':
    binary = Path(sys.argv[1]).resolve()
    output = Path(sys.argv[2]).resolve()
    generate(output)
    reading(binary, output)
    anchor(binary, output)
    breakpoints(binary, output)
    svg(binary, output)
    print('PASS: fixed image zoom, reading position, bitmap text, image sampling, size breakpoints, and SVG clips')
