import os
from pathlib import Path
from runpy import run_path
import subprocess
import sys
from PIL import ImageGrab

controls = run_path('/tmp/weststar-m24/experiments/i486/rust-renderer/m28/test-browser-controls.py')
wait, xdo = controls['wait'], controls['xdo']
binary, page, output = (Path(p).resolve() for p in sys.argv[1:])
output.mkdir(parents=True, exist_ok=True)

for w, h, zoom in [(800,600,100),(1600,900,100),(800,600,50)]:
    log = output / f'{w}x{h}-{zoom}.log'
    with log.open('wb') as trace:
        process = subprocess.Popen([str(binary), '--x11', page.as_uri()], stdout=trace, stderr=trace,
                                   env=os.environ | {'M15_PROFILE':'1', 'M25_EAGER_IMAGES':'1'})
        try:
            wait(process, log, lambda: 'M18 FINAL_PRESENT_US' in log.read_text(), 25)
            win = xdo('search','--name','Stele / Weststar M13')
            xdo('windowmove',win,0,0)
            xdo('windowfocus',win)
            start = log.stat().st_size
            xdo('windowsize',win,w,h)
            wait(process,log,lambda: 'M28 SCROLL_PRESENT' in log.read_text()[start:], 25)
            if zoom != 100:
                for _ in range(2):
                    start = log.stat().st_size
                    xdo('key','ctrl+minus')
                    wait(process,log,lambda: 'M28 SCROLL_PRESENT' in log.read_text()[start:], 25)
            ImageGrab.grab(bbox=(0,0,w,h)).save(log.with_suffix('.png'))
            for step in (1,2):
                start = log.stat().st_size
                xdo('key','Page_Down')
                wait(process,log,lambda: 'M28 SCROLL_PRESENT' in log.read_text()[start:],25)
                ImageGrab.grab(bbox=(0,0,w,h)).save(log.with_name(log.stem+f'-page{step}.png'))
        finally:
            process.terminate()
            process.wait(timeout=5)
