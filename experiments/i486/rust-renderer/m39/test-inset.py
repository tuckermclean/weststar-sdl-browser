"""Verify rounded clipping, shadow falloff, and zoom with the i486 painter."""
import argparse
import os
from pathlib import Path
import re
from runpy import run_path

from PIL import ImageChops

m37 = run_path(str(Path(__file__).resolve().parents[1] / 'm37' / 'test-interaction.py'))
browser, frame, xdo, wait = (m37[name] for name in ('browser', 'frame', 'xdo', 'wait'))


def check(image, zoom):
    def pixel(x, y):
        return image.getpixel((int(x * zoom), 28 + int(y * zoom)))

    # Diffuse white shadow on black. A clipped stroke has a flat band
    # followed by a single sharp edge.
    ramp = [pixel(220, y)[0] for y in (16, 30, 44, 58, 72, 86, 100)]
    assert 94 < ramp[0] < 145, ramp
    assert all(a > b for a, b in zip(ramp, ramp[1:])), ramp
    assert max(a - b for a, b in zip(ramp, ramp[1:])) < 42, ramp
    assert ramp[-1] < 10, ramp
    assert max(pixel(220, 120)) <= 4

    # A hard shadow applies offset and spread inside the padding edge.
    assert pixel(471, 44) == (0, 0, 0), 'shadow crossed transparent border'
    assert pixel(484, 44) == (255, 0, 0)
    assert pixel(507, 53) == (0, 0, 0)
    assert pixel(604, 48) == (0, 0, 0)
    assert pixel(471, 11) == (255, 255, 255), 'rounded corner leaked'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(exist_ok=True, parents=True)
    page = output / 'inset.html'
    page.write_text('''<!doctype html><style>
      body { margin: 0; background: white; min-height: 1200px }
      div { position: absolute; top: 10px; background: black; box-sizing: border-box }
      #blur { left: 20px; width: 400px; height: 220px;
              box-shadow: inset 0 0 80px white }
      #hard { left: 470px; width: 160px; height: 100px; border: 12px solid transparent;
              border-radius: 28px; box-shadow: inset 12px 4px 0 5px red }
      </style><div id=blur></div><div id=hard></div>''')
    log = output / 'inset.log'
    os.environ['M14_FULL_REDRAW'] = '1'
    with browser(args.binary.resolve(), page.as_uri(), log) as (process, window):
        xdo('mousemove', 700, 15)
        for zoom, key in ((1, None), (0.75, 'ctrl+minus'), (0.5, 'ctrl+minus'), (1, 'ctrl+0')):
            if key:
                start = log.stat().st_size
                xdo('key', key)
                wait(process, log, lambda: 'M28 SCROLL_PRESENT' in log.read_text()[start:])
            image = frame()
            image.save(output / f'inset-{zoom}.png')
            check(image, zoom)

        start = log.stat().st_size
        xdo('key', 'Down')
        wait(process, log, lambda: 'M28 SCROLL_PRESENT' in log.read_text()[start:])
        shift = int(re.search(r'M28 SCROLL_PRESENT y=(\d+)', log.read_text()[start:])[1])
        assert 0 < shift < 180
        previous = image.crop((20, 28 + shift, 420, 258))
        scrolled = frame().crop((20, 28, 420, 258 - shift))
        assert ImageChops.difference(previous, scrolled).getbbox() is None
    print('PASS: inset shadow falloff, padding clip, spread, zoom, and scroll parity')


if __name__ == '__main__':
    main()
