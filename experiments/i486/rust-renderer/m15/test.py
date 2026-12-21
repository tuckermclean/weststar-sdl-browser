"""Compare the frozen M14 binary and M15 at exact pixels; record paint/row timings."""
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
import subprocess, os, sys, threading, json, re, statistics, hashlib
from PIL import Image, ImageChops
root,old,new,out=map(lambda x:Path(x).resolve(),sys.argv[1:])
out.mkdir(parents=True,exist_ok=True)
fixture=root/'m15';fixture.mkdir(exist_ok=True)
# Distinct rows, alpha, overlaps and text across band boundaries.
body=''.join(f'<div style="height:39px;background:#{(i*8191+0x246831)%0xffffff:06x};color:white">Row {i} — scroll fidelity</div>' for i in range(100))
def case(name,contents,style=''):
 (fixture/f'{name}.html').write_text(f'<!doctype html><html><head><style>body{{margin:0}}{style}</style></head><body>{contents}</body></html>')
 return f'm15/{name}.html'
plain=case('plain',body)
# The local effects occupy a short band near the top; later offsets must reuse.
local=case('local', '<div style="position:absolute;top:91px;left:20px;width:200px;height:46px;background:#cc2277;opacity:0.5;z-index:3"><b>Opacity group</b></div><div style="position:absolute;top:147px;left:240px;width:100px;height:50px;background:#fedcba;box-shadow:inset 0 0 8px #334455, 0 8px 6px #663311;z-index:3">Shadow</div>'+body)
filter_case=case('color-filter','<div style="position:absolute;top:110px;left:25px;width:190px;height:56px;background:#ef1278;filter:grayscale(1);z-index:3"><b>Filtered group</b></div>'+body)
# Background coordinates depend on viewport, but are clipped by this box.
Image.new('RGB',(8,8),(10,80,180)).save(fixture/'tile.png')
im=Image.open(fixture/'tile.png');im.paste((180,210,25),(0,0,4,4));im.save(fixture/'tile.png')
localbg=case('local-bg','<div style="height:170px;background:url(tile.png) repeat fixed">Fixed background in local box</div>'+body)
fixed=case('fixed','<div style="position:fixed;top:0;left:0;width:70px;height:45px;background:#ff0099;z-index:2">Fixed</div>'+body)
sticky=case('sticky','<div style="position:sticky;top:0;height:30px;background:#ff0099">Sticky</div>'+body)
rootbg=case('root-bg',body,'body{background:url(tile.png) repeat fixed}')
xf=case('unknown','<div style="transform:rotate(7deg);width:100px;height:50px;background:red">Transform</div>'+body)
# A long effect group must not be mistaken for just its first line or clipped to viewport.
wide=case('group','<section style="opacity:.6;background:#e2d774;height:auto">'+body+'</section>')
inline=case('inline','<p style="margin-top:90px">Text <span style="box-shadow:0 3px 4px #111;display:inline-block;width:140px;height:45px;background:#df73eb;opacity:.7">inline effect</span> and more</p>'+body)
requests=[]
class Handler(SimpleHTTPRequestHandler):
 def do_GET(self): requests.append(self.path);super().do_GET()
 def log_message(self,*args):pass
server=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start();base=f'http://127.0.0.1:{server.server_port}'
def run(label,binary,path,full=False,long=False,profile=False):
 dest=out/label;dest.mkdir(exist_ok=True);env=os.environ.copy()
 if full:env['M14_FULL_REDRAW']='1'
 else:env.pop('M14_FULL_REDRAW',None)
 if profile:env['M15_PROFILE']='1'
 else:env.pop('M15_PROFILE',None)
 cmd=['qemu-i386','-cpu','486',str(binary),'--trusted-network','--m15-scroll' if long else '--m14-scroll',str(dest),base+'/'+path]
 try:
  p=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env,timeout=240)
  rc=p.returncode;log=p.stdout.decode(errors='replace')
 except subprocess.TimeoutExpired as e:rc=124;log=(e.stdout or b'').decode(errors='replace')
 (out/f'{label}.log').write_text(log)
 for ppm in dest.glob('*.ppm'):
  with Image.open(ppm) as im:im.save(ppm.with_suffix('.png'))
  ppm.unlink()
 assert rc==0,(label,rc,log[-3000:])
 rows=[tuple(map(int,m)) for m in re.findall(r'M14 SCROLL y=(\d+) rows=(\d+) us=(\d+)',log)]
 assert len(rows)==(22 if long else 11),(label,rows,log[-2000:])
 return rows,dest,log

def parity(a,b,n,label):
 diffs=[]
 for j in range(n):
  with Image.open(a/f'0-{j}.png') as src,Image.open(b/f'0-{j}.png') as dst:
   diff=ImageChops.difference(src.convert('RGB'),dst.convert('RGB'))
   if diff.getbbox():
    diff.save(out/f'{label}-diff-{j}.png');diffs.append({'frame':j,'bbox':diff.getbbox()})
 return diffs

def summarize(rows):
 j=[k for k in range(1,7) if rows[k][0]!=rows[k-1][0]]
 return {'median_us':statistics.median(rows[k][2] for k in j),'median_rows':statistics.median(rows[k][1] for k in j)} if j else {}

try:
 results=[];failures=[]
 cases=[('plain',plain),('local',local),('filter',filter_case),('local-bg',localbg),('fixed',fixed),('sticky',sticky),('root-bg',rootbg),('transform',xf),('group',wide),('inline',inline),('simple','simple/index.html'),('wiki','wikipedia-486/index.html'),('zen','zen-214/index.html'),('flex','flex-grid/index.html')]
 # Freeze reference paint policy, not merely binary success; compare first paint
 # and all incremental frames directly to M14's full-repaint output.
 for name,path in cases:
  old_rows,old_out,old_log=run(f'{name}-m14',old,path,full=True)
  new_rows,new_out,new_log=run(f'{name}-m15',new,path)
  diff=parity(old_out,new_out,len(old_rows),name)
  plan=re.findall(r'M15 plan reuse=(\d+) spans=(\d+) local=(\d+) global=(\d+)',new_log)
  item={'name':name,'path':path,'old':old_rows,'new':new_rows,'old_small':summarize(old_rows),'new_small':summarize(new_rows),'plan':plan,'diffs':diff}
  if diff:failures.append((name,'pixel parity',diff))
  if name=='plain' and new_rows[1][1]!=32:failures.append((name,'32-row path not used'))
  if name in ('fixed','sticky','root-bg','transform') and any(x[1]!=480 for x in new_rows[:-1]):failures.append((name,'unsafe fallback missed'))
  if name=='wiki' and item['new_small'].get('median_rows',480)>=480:failures.append((name,'no median row reduction'))
  if name in ('local','filter','local-bg','inline') and not any(0<x[1]<480 for x in new_rows[1:9]):failures.append((name,'local effect prevented every scroll reuse'))
  results.append(item);(out/'summary.json').write_text(json.dumps(results,indent=2));print('M15_CASE',json.dumps(item),flush=True)
 # Additional offsets around 128-row seams and lower parts of long pages.
 for name,path in [('wiki','wikipedia-486/index.html'),('zen','zen-214/index.html'),('local',local),('inline',inline)]:
  a,ad,_=run(f'{name}-long-full',new,path,full=True,long=True)
  b,bd,_=run(f'{name}-long-delta',new,path,long=True,profile=True)
  diff=parity(ad,bd,len(a),f'{name}-long')
  if diff:failures.append((name,'deep/boundary pixel parity',diff))
  entry={'name':name,'full':a,'delta':b,'diffs':diff}
  (out/f'{name}-long.json').write_text(json.dumps(entry,indent=2));print('M15_LONG',json.dumps(entry),flush=True)
 (out/'failures.json').write_text(json.dumps(failures,indent=2))
 assert not failures,failures
 print('M15_OK: frozen M14 pixel parity, wiki row reduction, bounded effects and conservative fallback',flush=True)
finally:
 server.shutdown();(out/'requests.json').write_text(json.dumps(requests,indent=2))
