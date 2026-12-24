import os
from pathlib import Path
from runpy import run_path
import subprocess
import sys
from PIL import ImageGrab

api = run_path('/tmp/weststar-m24/experiments/i486/rust-renderer/m28/test-browser-controls.py')
wait, xdo = api['wait'], api['xdo']
binary, zen, output = [Path(p).resolve() for p in sys.argv[1:4]]
output.mkdir(exist_ok=True)
cases = [(800,600,100,zen),(800,600,50,zen),(1440,900,100,zen)]
for width,height,zoom,path in cases:
    name = f'{path.stem}-{width}x{height}-{zoom}'
    trace = output / (name+'.log')
    def frame(tag):
        ImageGrab.grab(bbox=(0,0,width,height)).save(output / (name+tag+'.png'))
    with trace.open('wb') as sink:
        process = subprocess.Popen([str(binary),'--x11',path.as_uri()],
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
            frame('')
        finally:
            process.terminate()
            process.wait(timeout=5)
    print(name, flush=True)
