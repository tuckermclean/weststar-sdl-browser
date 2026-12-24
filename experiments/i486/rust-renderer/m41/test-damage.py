"""Drive the AA button and check hover damage on a live i486 X11 window."""
import argparse
from pathlib import Path
import re
from runpy import run_path

from PIL import ImageChops


helper = run_path(str(Path(__file__).resolve().parents[1] / 'm37' / 'test-interaction.py'))
browser, frame, xdo, wait = (helper[name] for name in ('browser', 'frame', 'xdo', 'wait'))


def hover(binary, output):
    page = output / 'hover.html'
    page.write_text('''<!doctype html><style>
        body {margin:0; min-height:1200px}
        .box {position:absolute; top:60px; width:32px; height:24px; background:black}
        #one {left:55px} #two {left:610px}
        .box:hover {background-color:blue}
        </style><div id=one class=box></div><div id=two class=box></div>''')
    trace = output / 'hover.log'
    with browser(binary, page.as_uri(), trace) as (process, _):
        xdo('mousemove', 510, 24)
        still = frame().crop((0, 28, 800, 462))
        for x, active_colors in ((61, ((0, 0, 255), (0, 0, 0))),
                                 (619, ((0, 0, 0), (0, 0, 255))),
                                 (500, ((0, 0, 0), (0, 0, 0)))):
            start = trace.stat().st_size
            xdo('mousemove', x, 96)
            wait(process, trace, lambda: any('M28 SCROLL_PRESENT' in line
                 for line in trace.read_text()[start:].splitlines()))
            image = frame()
            assert (image.getpixel((61, 96)), image.getpixel((619, 96))) == active_colors
            changed = trace.read_text()[start:]
            stats = re.search(r'M41 DAMAGE pixels=(\d+) rows=(\d+) rects=(\d+)', changed)
            assert stats, changed
            assert 0 < int(stats[1]) <= 2 * 32 * 24, changed
            assert 'local=1' in changed, changed
        assert ImageChops.difference(still, frame().crop((0, 28, 800, 462))).getbbox() is None


def sibling_hover(binary, output):
    page = output / 'sibling.html'
    page.write_text('''<!doctype html><style>
        body {margin:0}
        div {position:absolute; top:60px; width:40px; height:30px; background:black}
        #trigger {left:40px} #other {left:630px}
        #trigger:hover + #other {background-color:blue}
        </style><div id=trigger></div><div id=other></div>''')
    trace = output / 'sibling.log'
    with browser(binary, page.as_uri(), trace) as (process, _):
        xdo('mousemove', 500, 15)
        before = frame().crop((0, 28, 800, 462))
        start = trace.stat().st_size
        xdo('mousemove', 50, 96)
        wait(process, trace, lambda: 'M28 SCROLL_PRESENT' in trace.read_text()[start:])
        after = frame().crop((0, 28, 800, 462))
        assert after.getpixel((640, 70)) == (0, 0, 255)
        assert ImageChops.difference(before, after).getbbox() == (630, 60, 670, 90)
        log = trace.read_text()[start:]
        assert 'local=0' in log and 'M41 DAMAGE pixels=1200 rows=30 rects=1' in log, log


def toggle(binary, output):
    page = output / 'edges.html'
    page.write_text('''<!doctype html><style>
        body {margin:0}
        #disk {margin:34px 70px; width:115px; height:115px;
               background:#000; border-radius:50%}
        </style><div id=disk></div>''')
    trace = output / 'edges.log'
    with browser(binary, page.as_uri(), trace) as (process, _):
        before = frame().crop((40, 28, 240, 230))
        background = before.getpixel((0, 0))
        assert len(set(before.getdata())) > 2
        for fast in (True, False):
            start = trace.stat().st_size
            xdo('mousemove', 764, 13, 'click', 1)
            wait(process, trace, lambda: 'M28 SCROLL_PRESENT' in trace.read_text()[start:])
            image = frame().crop((40, 28, 240, 230))
            if fast:
                assert set(image.getdata()) == {(0, 0, 0), background}
            else:
                assert ImageChops.difference(before, image).getbbox() is None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    hover(args.binary.resolve(), args.output.resolve())
    sibling_hover(args.binary.resolve(), args.output.resolve())
    toggle(args.binary.resolve(), args.output.resolve())
    print('PASS: local hover damage, separated dirty rectangles, and reversible AA toggle')


if __name__ == '__main__':
    main()
