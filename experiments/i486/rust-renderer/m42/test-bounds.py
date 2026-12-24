"""Compare bounded hover and focus repaints against the previous i486 build."""
import argparse
from pathlib import Path
import re
from runpy import run_path

from PIL import ImageChops


helper = run_path(str(Path(__file__).resolve().parents[1] / 'm37' / 'test-interaction.py'))
browser, frame, xdo, wait = (helper[name] for name in ('browser', 'frame', 'xdo', 'wait'))


def frames(binary, url, output, name, actions, bounded):
    trace = output / f'{name}.log'
    xdo('mousemove', 500, 15)
    with browser(binary, url, trace) as (process, _):
        result = [frame().crop((0, 28, 800, 462))]
        for event in actions:
            start = trace.stat().st_size
            xdo(*event)
            wait(process, trace, lambda: 'M28 SCROLL_PRESENT' in trace.read_text()[start:])
            data = trace.read_text()[start:]
            if bounded is not None:
                assert ('M42 BANDS' in data) == bounded, data
                if bounded:
                    rows = re.findall(r'M15 PROFILE scroll=\d+ rows=(\d+)', data)
                    assert rows and all(0 < int(row) < 434 for row in rows), data
            result.append(frame().crop((0, 28, 800, 462)))
        for i, image in enumerate(result):
            image.save(output / f'{name}-{i}.png')
        return result


def compare(previous, candidate, url, output, name, actions, bounded=True):
    old = frames(previous, url, output, f'{name}-previous', actions, None) if previous else []
    new = frames(candidate, url, output, f'{name}-candidate', actions, bounded)
    for i, (a, b) in enumerate(zip(old, new)):
        assert ImageChops.difference(a, b).getbbox() is None, (name, i)
    assert ImageChops.difference(new[0], new[1]).getbbox() is not None, name
    assert ImageChops.difference(new[0], new[-1]).getbbox() is None, name
    print(f'PASS: {name}, {len(new)} frames, {len(old)} reference comparisons', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('previous', nargs='?', type=Path, help='Optional reference executable')
    for name in ('candidate', 'acid', 'output'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    previous = args.previous.resolve() if args.previous else None
    candidate, acid, output = args.candidate.resolve(), args.acid.resolve(), args.output.resolve()
    output.mkdir(exist_ok=True, parents=True)
    compare(previous, candidate, acid.as_uri() + '#top', output, 'acid-nose',
            [('mousemove', 155, 219), ('mousemove', 640, 15)])

    page = output / 'link.html'
    page.write_text('''<!doctype html><style>body{margin:60px}a:hover{color:#a00000}
      </style><p><a href=#here>Hover over this link</a></p><p id=here>Destination</p>''')
    compare(previous, candidate, page.as_uri(), output, 'inline-link',
            [('mousemove', 80, 96), ('mousemove', 640, 15)])

    page = output / 'focus.html'
    page.write_text('''<!doctype html><style>body {margin:0} p {margin:60px 0 0 65px}
      </style><p><input name=first value=one></p><p><input name=second value=two></p>''')
    compare(previous, candidate, page.as_uri(), output, 'form-focus',
            [('mousemove', 90, 95, 'click', 1), ('key', 'Tab'), ('key', 'Escape')])

    page = output / 'reflow.html'
    page.write_text('''<!doctype html><style>body{margin:0}
      #trigger{width:70px;height:50px;background:black}
      #trigger:hover{height:160px}
      p{width:90px;height:70px;background:#278d50;margin:0}
      </style><div id=trigger></div><p></p>''')
    compare(previous, candidate, page.as_uri(), output, 'layout-hover',
            [('mousemove', 50, 50), ('mousemove', 640, 15)], bounded=False)


if __name__ == '__main__':
    main()
