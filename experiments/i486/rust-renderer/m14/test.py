"""Red/green CSS import and exact RGB scrolling gate on i486 user-mode QEMU."""
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
import subprocess, os, sys, threading, json, re, statistics, hashlib
from PIL import Image

root,old,new,out,zen=map(lambda x:Path(x).resolve(),sys.argv[1:])
out.mkdir(parents=True,exist_ok=True)
fixture=root/'m14'; fixture.mkdir(exist_ok=True)
for folder in ('css/nested','img','wrong','docs'): (fixture/folder).mkdir(parents=True,exist_ok=True)
(fixture/'css/main.css').write_text('''@import "nested/one.css" screen;
@import url("not-found.css");
@import "never.css" print;
body{margin:0;background:white;color:#223344}
.parent{background:#c43129;width:120px;height:50px}
.order{background:#1833b5;width:120px;height:48px}
.pic{background-image:url(../img/blue.png);background-repeat:no-repeat;width:64px;height:64px}
''')
(fixture/'css/nested/one.css').write_text('''@import '../main.css';
@import 'two.css';
.imported{background:#25814e;width:120px;height:48px}
.order{background:#ff9922}
''')
(fixture/'css/nested/two.css').write_text('.nested{background:#aa338a;width:120px;height:48px}')
(fixture/'css/never.css').write_text('body{background:#ff00ff !important}')
Image.new('RGB',(64,64),(10,80,180)).save(fixture/'img/blue.png')
(fixture/'docs/imports.html').write_text('''<!doctype html><html><head><link rel="stylesheet" href="../wrong/redirect.css" media="screen"></head><body><div class="parent">Parent</div><div class="imported">Imported</div><div class="nested">Nested</div><div class="order">Cascade order</div><div class="pic"></div></body></html>''')
(fixture/'docs/comment.html').write_text('''<!doctype html><html><head><style>/* example: @import ignored.css */body{margin:0;background:#045a76}</style></head><body>Comment must not drop the sheet</body></html>''')
(fixture/'docs/inline.html').write_text('''<!doctype html><html><head><style>@import '../css/nested/two.css';body{margin:0}.parent{background:#c43129;width:120px;height:50px}</style></head><body><div class="parent">Inline</div><div class="nested">Imported</div></body></html>''')
body=''.join(f'<div style="height:39px;background:#{(i*8191+0x246831)%0xffffff:06x};color:white">Row {i} — scroll fidelity</div>' for i in range(70))
(fixture/'docs/scroll.html').write_text('<!doctype html><html><body style="margin:0">'+body+'</body></html>')
(fixture/'docs/fixed.html').write_text('<!doctype html><html><body style="margin:0"><div style="position:fixed;top:0;left:0;width:70px;height:45px;background:#ff0099;z-index:2">Fixed</div>'+body+'</body></html>')
(fixture/'docs/sticky.html').write_text('<!doctype html><html><body style="margin:0"><div style="position:sticky;top:0;height:30px;background:#ff0099">Sticky</div>'+body+'</body></html>')
(fixture/'docs/fixed-bg.html').write_text('<!doctype html><html><body style="margin:0;background-image:url(../img/blue.png);background-attachment:fixed">'+body+'</body></html>')
# The official Zen Garden source is served without rewriting CSS or encoded
# assets; only the fixture's stylesheet link is pointed at the design folder.
# The replay HTML is the previously captured real Zen Garden document.
import shutil
zen_dir=root/'zen-source'
if zen_dir.exists():shutil.rmtree(zen_dir)
zen_dir.mkdir()
html=(root/'zen-214/index.html').read_text()
designs=[]
for id in ('001','005','100','150','200','214','215','216','217','218','219','220','221'):
    if not (zen/id/f'{id}.css').is_file():continue
    shutil.copytree(zen/id,zen_dir/id)
    # Keep the original design CSS and directory layout. URLs pointing to other
    # selected design directories retain the common /zen-source prefix.
    rewritten,n=re.subn(r'(?i)(href=["\'])sheet-00\.css(["\'])',rf'\g<1>../zen-source/{id}/{id}.css\2',html,count=1)
    assert n==1,'Zen replay link changed'
    d=root/f'zen-{id}-original';d.mkdir(exist_ok=True);(d/'index.html').write_text(rewritten)
    designs.append((id,f'zen-{id}-original/index.html'))
assert len(designs)>=8,designs
(out/'zen-inputs.json').write_text(json.dumps([{ 'id':id, 'sha256':hashlib.sha256((zen/id/f'{id}.css').read_bytes()).hexdigest(), 'has_import':'@import' in (zen/id/f'{id}.css').read_text(errors='replace').lower()} for id,_ in designs],indent=2))
requests=[]
class Handler(SimpleHTTPRequestHandler):
    def do_GET(self):
        requests.append(self.path)
        if self.path=='/m14/wrong/redirect.css':
            self.send_response(302);self.send_header('Location','/m14/css/main.css');self.end_headers();return
        super().do_GET()
    def log_message(self,*args):pass
server=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
base=f'http://127.0.0.1:{server.server_port}'
def run(label,binary,paths,mode='--m13-replay',full=False,timeout=120):
    dest=out/label;dest.mkdir(exist_ok=True)
    env=os.environ.copy()
    if full:env['M14_FULL_REDRAW']='1'
    else:env.pop('M14_FULL_REDRAW',None)
    start=len(requests)
    cmd=['qemu-i386','-cpu','486',str(binary),'--trusted-network',mode,str(dest),*[base+'/'+p for p in paths]]
    try:
        p=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env,timeout=timeout)
        rc=p.returncode;log=p.stdout.decode(errors='replace')
    except subprocess.TimeoutExpired as e:
        rc=124;log=(e.stdout or b'').decode(errors='replace')
    (out/f'{label}.log').write_text(log)
    hit=requests[start:]
    for ppm in dest.glob('*.ppm'):
        with Image.open(ppm) as im:im.save(ppm.with_suffix('.png'))
        ppm.unlink()
    return rc,log,dest,hit

def count(path,rgb):
    with Image.open(path) as im:return sum(n for n,c in im.convert('RGB').getcolors(800*480) if c==rgb)

def rgb(path):
    with Image.open(path) as im:return im.convert('RGB').tobytes()

try:
    paths=['m14/docs/imports.html','m14/docs/comment.html','m14/docs/inline.html']
    rc,log,red,hit=run('old-css',old,paths)
    assert rc==0,log[-3000:]
    assert count(red/'0-0.png',(196,49,41))<100, 'old build unexpectedly styled parent'
    assert count(red/'1-0.png',(4,90,118))<100,'old comment false-positive not reproduced'
    rc,log,green,hit=run('new-css',new,paths)
    assert rc==0,log[-3000:]
    for color in ((196,49,41),(37,129,78),(170,51,138),(24,51,181),(10,80,180)):
        assert count(green/'0-0.png',color)>1000,(color,log)
    assert count(green/'1-0.png',(4,90,118))>100000
    assert count(green/'2-0.png',(196,49,41))>1000
    assert count(green/'2-0.png',(170,51,138))>1000
    assert '/m14/css/never.css' not in hit,hit
    assert hit.count('/m14/css/main.css')==1,hit
    assert '/m14/img/blue.png' in hit,hit
    assert 'M14 CSS cycle:' in log,log
    print('M14_CSS_OK: redirect-relative URLs, nested and inline imports, cycles, skipped print, failed import, comments, source order')
    # Test offsets forwards, backwards, a page jump, a no-op, and fixed/sticky
    # fallbacks. Strict pixel parity, not merely successful exits.
    scroll_cases=['m14/docs/scroll.html','m14/docs/fixed.html','m14/docs/sticky.html','m14/docs/fixed-bg.html','simple/index.html','wikipedia-486/index.html','zen-214/index.html','flex-grid/index.html']
    records=[]
    for i,case in enumerate(scroll_cases):
        both=[]
        for mode,full in [('full',True),('delta',False)]:
            rc,log,dest,hit=run(f'scroll-{i}-{mode}',new,[case],'--m14-scroll',full,timeout=180)
            assert rc==0,log[-3000:]
            rows=[tuple(map(int,m)) for m in re.findall(r'M14 SCROLL y=(\d+) rows=(\d+) us=(\d+)',log)]
            assert len(rows)==11,log
            both.append((rows,dest))
        full,delta=both
        assert all(r[1]==480 for r in full[0]),full[0]
        diffs=[j for j in range(11) if rgb(full[1]/f'0-{j}.png')!=rgb(delta[1]/f'0-{j}.png')]
        assert not diffs,(case,diffs)
        if i==0:assert delta[0][1][1]==32 and delta[0][4][1]==32 and delta[0][-1][1]==0,delta[0]
        if 1<=i<=3:assert all(r[1]==480 for r in delta[0]),(case,delta[0])
        small=[j for j in range(1,7) if full[0][j][0]!=full[0][j-1][0]]
        records.append({'case':case,'full':full[0],'delta':delta[0], 'pixel_parity':True,'small_full_us':statistics.median([full[0][j][2] for j in small]) if small else None,'small_delta_us':statistics.median([delta[0][j][2] for j in small]) if small else None})
        print('M14_SCROLL_OK',json.dumps(records[-1]))
        (out/'scroll.json').write_text(json.dumps(records,indent=2))
    # Diagnostic sweep, not a fidelity pass based merely on page loading.
    report=[]
    for id,path in designs:
        row={'id':id}
        for label,binary in [('old',old),('new',new)]:
            rc,log,dest,hit=run(f'zen-{id}-{label}',binary,[path],timeout=90)
            row[label]={'exit':rc,'css_fetched':log.count('M13 CSS '),'decoded_images':log.count('M13 IMAGE '),'omitted':log.count('M13 OMIT '),'frames':len(list(dest.glob('*.png'))),'sheets':re.findall(r'M14 CSS sheets=(\d+)',log)}
        report.append(row)
        print('M14_ZEN',json.dumps(row),flush=True)
        (out/'zen.json').write_text(json.dumps(report,indent=2))
    # Report unstyled/failed designs; screenshots are the fidelity evidence.
    print('M14_ZEN_SWEEP_DONE',len(report),flush=True)
finally:
    server.shutdown()
    (out/'requests.json').write_text(json.dumps(requests,indent=2))
