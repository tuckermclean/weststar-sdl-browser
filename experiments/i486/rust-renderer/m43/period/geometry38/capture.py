import os
from pathlib import Path
from runpy import run_path
import subprocess
import sys
from PIL import ImageGrab

api = run_path('/tmp/weststar-m24/experiments/i486/rust-renderer/m28/test-browser-controls.py')
wait, xdo = api['wait'], api['xdo']
binary, acid, zen, output = [Path(p).resolve() for p in sys.argv[1:5]]
output.mkdir(exist_ok=True)
cases = [(800,600,50,acid), (800,600,75,acid), (800,600,125,acid), (800,600,150,acid),
         (800,600,50,zen), (1200,760,100,zen), (1440,900,100,zen),
         (1920,1080,100,zen), (2400,1000,100,zen)]
for width,height,zoom,path in cases:
    name = f'{path.stem}-{width}x{height}-{zoom}'
    trace = output / (name+'.log')
    def frame(tag):
        ImageGrab.grab(bbox=(0,0,width,height)).save(output / (name+tag+'.png'))
    with trace.open('wb') as sink:
        process = subprocess.Popen([str(binary),'--x11',path.as_uri()+('#top' if path==acid else '')],
                                  env=os.environ|{'M15_PROFILE':'1','M25_EAGER_IMAGES':'1','M23_LAYOUT_TRACE': str(output/(name+'.tsv'))},
                                  stdout=sink,stderr=sink)
        try:
            wait(process, trace, lambda: 'M18 FINAL_PRESENT_US' in trace.read_text(), 30)
            wid = xdo('search','--name','Stele / Weststar M13')
            xdo('windowmove',wid,0,0)
            xdo('windowfocus',wid)
            xdo('mousemove',width-2,height+1)
            def change(*command):
                save = trace.stat().st_size
                xdo(*command)
                wait(process,trace,lambda:'M28 SCROLL_PRESENT' in trace.read_text()[save:],30)
            change('windowsize',wid,width,height)
            for _ in range(abs(zoom-100)//25):
                change('key','ctrl+minus' if zoom<100 else 'ctrl+plus')
            if path == acid:
                # Re-open the same fragment to align the viewport to the heading
                # after the test's reading position has been resized.
                xdo('key','ctrl+l','ctrl+a')
                xdo('type',path.as_uri()+'#top')
                mark=trace.stat().st_size
                xdo('key','Return')
                wait(process,trace,lambda:'M19 ANCHOR #top' in trace.read_text()[mark:],30)
                wait(process,trace,lambda:'M28 SCROLL_PRESENT' in trace.read_text()[mark:],30)
                frame('')
            else:
                frame('')
                for i in range(1,3):
                    change('key','Page_Down')
                    frame(f'-{i}')
                mark=trace.stat().st_size
                xdo('key','End')
                import time
                time.sleep(0.25)
                if 'M29 PAINT_BEGIN' in trace.read_text()[mark:]:
                    wait(process,trace,lambda:'M28 SCROLL_PRESENT' in trace.read_text()[mark:],30)
                frame('-end')
        finally:
            process.terminate()
            process.wait(timeout=5)
    print(name, flush=True)
