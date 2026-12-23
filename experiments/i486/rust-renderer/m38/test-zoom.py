"""Check a retained Acid2 fragment through real zoom operations on i486."""
import argparse
from pathlib import Path
from runpy import run_path

from PIL import Image, ImageGrab

m37 = run_path(str(Path(__file__).resolve().parents[1] / 'm37' / 'test-interaction.py'))
browser, xdo, wait = (m37[name] for name in ('browser', 'xdo', 'wait'))


def verify_face(image, reference, zoom):
    scale = zoom / 100
    face = image.crop(tuple(round(value) for value in (
        72 * scale, 28 + 108 * scale, 240 * scale, 28 + 276 * scale)))
    expected = reference.resize(face.size, Image.Resampling.NEAREST)
    # Fractional pixel edges can affect one row of pixels on either side.
    # Compare flat interiors and allow the embedded eyes to resample.
    compared = wrong = 0
    for y in range(1, face.height - 1):
        if round(36 * scale) - 1 <= y <= round(60 * scale) + 1:
            continue
        for x in range(1, face.width - 1):
            color = expected.getpixel((x, y))
            if any(expected.getpixel((x + dx, y + dy)) != color
                   for dx, dy in ((0, -1), (-1, 0), (1, 0), (0, 1))):
                continue
            compared += 1
            wrong += face.getpixel((x, y)) != color
    assert wrong < compared * 0.015, (zoom, wrong, compared)
    face_top = 28 + round(108 * scale)
    assert image.getpixel((round(150 * scale), face_top + 2)) == (0, 0, 0), zoom
    # Uncovered cells should never show the test's bright red fallback.
    assert sum(pixel == (255, 0, 0) for pixel in face.getdata()) <= 2, zoom
    below = image.crop((0, round(28 + 276 * scale), round(72 * scale),
                        min(image.height - 18, round(28 + 310 * scale))))
    assert (255, 0, 0) not in below.getdata(), zoom


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    parser.add_argument('acid2', type=Path)
    parser.add_argument('reference', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    reference = Image.open(args.reference).convert('RGB')
    log = args.output / 'zoom.log'
    url = args.acid2.resolve().as_uri() + '#top'
    with browser(args.binary.resolve(), url, log) as (process, window):
        def change(*event):
            start = log.stat().st_size
            xdo(*event)
            wait(process, log, lambda: 'M28 SCROLL_PRESENT' in log.read_text()[start:])

        xdo('mousemove', 650, 15)
        change('windowsize', window, 800, 600)
        for zoom, key in [(100, None), (75, 'minus'), (50, 'minus'),
                          (75, 'plus'), (100, 'plus'), (125, 'plus'),
                          (150, 'plus'), (175, 'plus'), (200, 'plus'), (100, '0')]:
            if key:
                change('key', f'ctrl+{key}')
            frame = ImageGrab.grab(bbox=(0, 0, 800, 600)).convert('RGB')
            frame.save(args.output / f'acid2-{zoom}.png')
            verify_face(frame, reference, zoom)
        assert log.read_text().count('M13 DOCUMENT ') == 1
    print('PASS: Acid2 remains aligned on its fragment from 50% to 200%')


if __name__ == '__main__':
    main()
