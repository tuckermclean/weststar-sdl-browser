"""Exercise real pointer events, viewport CSS and float layout on the i486."""
import argparse
from contextlib import contextmanager
import os
from pathlib import Path
from runpy import run_path
import subprocess

from PIL import ImageGrab

controls = run_path(str(Path(__file__).resolve().parents[1] / 'm28' /
                        'test-browser-controls.py'))
wait, xdo = controls['wait'], controls['xdo']
BLACK = (0, 0, 0)
BLUE = (0, 0, 255)
WHITE = (255, 255, 255)
RAIL = (225, 225, 225)
INK = (9, 137, 65)


@contextmanager
def browser(binary, url, trace):
    env = os.environ | {'M15_PROFILE': '1', 'M25_EAGER_IMAGES': '1'}
    with trace.open('wb') as log:
        process = subprocess.Popen(
            ['qemu-i386', '-cpu', '486', str(binary), '--x11', url],
            stdout=log, stderr=log, env=env)
        try:
            wait(process, trace, lambda: 'M18 FINAL_PRESENT_US' in trace.read_text())
            window = xdo('search', '--name', 'Stele / Weststar M13')
            xdo('windowfocus', window)
            yield process, window
        finally:
            process.terminate()
            process.wait(timeout=5)


def frame():
    return ImageGrab.grab().convert('RGB')


def acid2(binary, acid, output):
    log = output / 'acid2.log'
    with browser(binary, acid.as_uri() + '#top', log) as (proc, _):
        # Move away first in case the pointer was already over the target.
        xdo('mousemove', 500, 300)
        nose = (155, 219)
        wait(proc, log, lambda: frame().getpixel(nose) == BLACK)
        still = frame()
        assert still.getpixel((795, 220)) == WHITE, 'root overflow:hidden drew a scrollbar'
        xdo('mousemove', *nose)
        wait(proc, log, lambda: frame().getpixel(nose) == BLUE)
        frame().crop((0, 0, 800, 480)).save(output / 'acid2-hover.png')
        xdo('mousemove', 650, 15)
        wait(proc, log, lambda: frame().getpixel(nose) == BLACK)
        frame().crop((0, 0, 800, 480)).save(output / 'acid2-restored.png')
        assert still.crop((72, 136, 240, 304)).tobytes() == (
            frame().crop((72, 136, 240, 304)).tobytes())


def overflow(binary, output):
    cases = [
        ('root-hidden-x', 'html{overflow-x:hidden;overflow-y:auto}', False, True, True),
        ('body-hidden-y', 'body{overflow-x:auto;overflow-y:hidden}', True, False, False),
        ('hidden-rails', 'html{scrollbar-width:none}', False, False, True),
        ('visible-rails', '', True, True, True),
    ]
    for name, css, horizontal, vertical, can_scroll_y in cases:
        page = output / (name + '.html')
        page.write_text('''<!doctype html><style>body{margin:0}
        #wide{width:1600px;height:1300px;background:white}
        #target{height:200px;background:#098941;margin-top:600px}''' + css +
                        '</style><div id=wide><div id=target></div></div>')
        log = output / (name + '.log')
        with browser(binary, page.as_uri(), log) as (proc, _):
            image = frame()
            assert (image.getpixel((700, 459)) == RAIL) == horizontal, name
            assert (image.getpixel((795, 400)) == RAIL) == vertical, name
            xdo('key', 'Page_Down')
            if can_scroll_y:
                wait(proc, log, lambda: 'M28 SCROLL_PRESENT y=480' in log.read_text())
                assert frame().getpixel((30, 200)) == INK, name
            else:
                # Order an X11 event after Page Down, then confirm it could
                # not change the document position.
                xdo('key', 'Right')
                wait(proc, log, lambda: 'M28 SCROLL_PRESENT y=0' in log.read_text())
                assert 'M28 SCROLL_PRESENT y=480' not in log.read_text(), name



def hover_with_nested_scroll(binary, output):
    page = output / 'nested-hover.html'
    page.write_text('''<!doctype html><style>body{margin:0}
    #panel{width:120px;height:90px;overflow:auto}
    #panel div{height:120px;background:#8d1731}
    #panel div+div{background:#098941}
    .actor{position:absolute;top:0;left:180px;width:80px;height:80px;background:black}
    .actor:hover{background:blue}
    </style><div id=panel><div></div><div></div></div><div class=actor></div>''')
    log = output / 'nested-hover.log'
    with browser(binary, page.as_uri(), log) as (proc, _):
        xdo('mousemove', 30, 65, 'click', '--repeat', 3, '5')
        wait(proc, log, lambda: frame().getpixel((30, 65)) == INK)
        xdo('mousemove', 210, 65)
        wait(proc, log, lambda: frame().getpixel((210, 65)) == BLUE)
        assert frame().getpixel((30, 65)) == INK
        xdo('mousemove', 550, 65)
        wait(proc, log, lambda: frame().getpixel((210, 65)) == BLACK)
        assert frame().getpixel((30, 65)) == INK


def responsive_float(binary, output):
    page = output / 'responsive-float.html'
    page.write_text('''<!doctype html><style>body{margin:0}
    article,aside{height:120px;background:#098941}
    @media(min-width:1132px){
      article{float:left;width:66%;margin:0 auto;padding:0 10%;box-sizing:border-box}
      aside{position:absolute;right:0;top:0;width:34%;background:#940812}
    }
    </style><article></article><aside></aside>''')
    log = output / 'responsive-float.log'
    with browser(binary, page.as_uri(), log) as (proc, window):
        before = log.stat().st_size
        xdo('windowsize', window, 1600, 900)
        wait(proc, log, lambda: 'M28 SCROLL_PRESENT' in log.read_text()[before:])
        assert frame().getpixel((12, 55)) == INK
        assert frame().getpixel((1060, 55)) == (148, 8, 18)
        before = log.stat().st_size
        xdo('windowsize', window, 800, 600)
        wait(proc, log, lambda: 'M28 SCROLL_PRESENT' in log.read_text()[before:])
        for _ in range(2):
            before = log.stat().st_size
            xdo('key', 'ctrl+minus')
            wait(proc, log, lambda: 'M28 SCROLL_PRESENT' in log.read_text()[before:])
        assert frame().getpixel((12, 55)) == INK
        assert frame().getpixel((530, 55)) == (148, 8, 18)


def generated_spacing(binary, output):
    page = output / 'generated-spacing.html'
    page.write_text('''<!doctype html><style>
    body{margin:0}h2{margin:0;font:16px/20px sans-serif}
    h2::before{content:" ";padding:50px}
    </style><h2>Heading</h2>''')
    with browser(binary, page.as_uri(), output / 'generated-spacing.log'):
        pixels = frame()
        x = next(x for x in range(200) for y in range(28, 52)
                 if max(pixels.getpixel((x, y))) < 80)
        assert 100 <= x <= 104, x
        assert all(min(p) >= 245 for p in pixels.crop((0, 52, 200, 120)).getdata())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    parser.add_argument('acid2', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    acid2(args.binary.resolve(), args.acid2.resolve(), args.output)
    overflow(args.binary.resolve(), args.output)
    hover_with_nested_scroll(args.binary.resolve(), args.output)
    responsive_float(args.binary.resolve(), args.output)
    generated_spacing(args.binary.resolve(), args.output)
    print('PASS: Acid2 hover, viewport overflow, responsive floats, and generated inline spacing')
