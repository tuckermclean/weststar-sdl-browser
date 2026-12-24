"""Compare the viewport against the released i486 painter pixel for pixel."""
import argparse
from pathlib import Path
from runpy import run_path

from PIL import ImageChops


m37 = run_path(str(Path(__file__).resolve().parents[1] / 'm37' / 'test-interaction.py'))
browser, frame, xdo, wait = (m37[name] for name in ('browser', 'frame', 'xdo', 'wait'))

FIXTURE = '''<!doctype html><style>
  body { margin:0; min-height:1400px; background:
    linear-gradient(to right, white 0 66%, #e5ede8 66% 100%) }
  section { position:relative; width:75%; height:260px; margin:20px auto }
  .hard { background:linear-gradient(to right, #283694 0 47.9%, #d1f3bd 47.9% 100%) }
  .rounded { position:absolute; left:9%; right:10%; top:65px; height:150px;
    border-radius:23px; opacity:.8;
    background:repeating-linear-gradient(to left,
      rgba(33,188,177,.7) 3px, rgba(20,11,23,.35) 14px, #e1a923 14px, #e1a923 21px) }
  .rotated { height:220px; transform:rotate(5deg); background:linear-gradient(to right,
    rgba(200,139,185,.2), #47358c 55%, #f2db89) }
  .diagonal { height:226px; background:linear-gradient(89.25deg,
    #bc9e72, #030a05 32%, #23d3fa 32%, #e3f7f9) }
  .vertical { height:240px; background:linear-gradient(to bottom, #5fc812, #fa11ae) }
  </style>
  <section class=hard><div class=rounded></div></section>
  <section class=rotated></section><section class=diagonal></section>
  <section class=vertical></section>'''


def capture(binary, page, output, name, width, height, actions):
    log = output / f'{name}.log'
    with browser(binary, page.as_uri(), log) as (process, window):
        xdo('windowmove', window, 0, 0)
        xdo('mousemove', width - 2, 14)

        def change(*event):
            start = log.stat().st_size
            xdo(*event)
            wait(process, log, lambda: 'M28 SCROLL_PRESENT' in log.read_text()[start:])

        change('windowsize', window, width, height)
        frames = []
        for i, key in enumerate(actions):
            if key:
                change('key', key)
            image = frame().crop((0, 28, width, height - 18))
            image.save(output / f'{name}-{i}.png')
            frames.append(image)
        return frames


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ('previous', 'candidate', 'zen', 'output'):
        parser.add_argument(argument, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(exist_ok=True, parents=True)
    fixture = output / 'gradients.html'
    fixture.write_text(FIXTURE)
    cases = [
        ('zen-800', args.zen.resolve(), 800, 600,
         (None, 'ctrl+minus', 'ctrl+minus', 'Page_Down', 'Page_Up')),
        ('zen-1440', args.zen.resolve(), 1440, 900, (None, 'Down')),
        ('gradient', fixture, 800, 600,
         (None, 'Page_Down', 'Page_Up', 'ctrl+plus', 'Page_Down', 'ctrl+0')),
    ]
    for name, page, width, height, actions in cases:
        previous = capture(args.previous.resolve(), page, output, name + '-previous',
                           width, height, actions)
        candidate = capture(args.candidate.resolve(), page, output, name + '-candidate',
                            width, height, actions)
        for i, (a, b) in enumerate(zip(previous, candidate)):
            box = ImageChops.difference(a, b).getbbox()
            assert box is None, (name, actions[i], box)
        print(f'PASS: {name}, {len(actions)} pixel-identical viewports', flush=True)


if __name__ == '__main__':
    main()
