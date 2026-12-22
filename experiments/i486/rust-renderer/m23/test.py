"""Ratio arithmetic regression: real static i486 capture vs numerical reference."""
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from functools import partial
from PIL import Image,ImageChops
import os,sys,subprocess,threading,json
root,old,new,out=map(lambda s:Path(s).resolve(),sys.argv[1:])
out.mkdir(parents=True,exist_ok=True)
p=root/'m23';p.mkdir(exist_ok=True)
common="""<!doctype html><meta charset=utf-8><style>
body{margin:0;background:white}
.ratio{width:320px;background:#20b040;--columns:4;--rows:2;
 --cell-w:calc(320 / var(--columns));--cell-h:calc(80 / var(--rows))}
.grid{display:grid;grid-template-columns:repeat(var(--columns),minmax(0,1fr));
 grid-template-rows:repeat(var(--rows),minmax(min-content,1fr))}
.marker{height:14px;width:320px;background:#e02020}
</style>"""
variants={
 'numeric':'4 / 1',
 'calculated':'calc(8 * 2) / calc(2 * 2)',
 'variables':'calc(var(--cell-w) * var(--columns)) / calc(var(--cell-h) * var(--rows))',
 'invalid':'calc(10px) / 1',
 'none':'auto',
}
for variant,value in variants.items():
 for mode in ('block','grid'):
  (p/(variant+'-'+mode+'.html')).write_text(common+'<style>.ratio{aspect-ratio:'+value+'}</style><div class="ratio '+mode+'"></div><div class="marker"></div>')
(p/'query-height.html').write_text("""<!doctype html><meta charset=utf-8><style>
body{margin:0;background:white}
.c{container-type:inline-size;width:300px}
.s{height:40px;width:80px;background:#e02020}
@container (width < 400px){.s{height:80px;background:#20b040}}
</style><div class="c"><div class="s"></div></div>""")
(p/'size-query.html').write_text("""<!doctype html><meta charset=utf-8><style>
body{margin:0;background:white}
.c{container-type:size;width:300px;height:120px}
.s{height:40px;width:80px;background:#e02020}
@container (height > 100px){.s{background:#20b040}}
</style><div class="c"><div class="s"></div></div>""")
class H(SimpleHTTPRequestHandler):
 def log_message(self,*args):pass
server=ThreadingHTTPServer(('127.0.0.1',0),partial(H,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
base=f'http://127.0.0.1:{server.server_port}/'
env=os.environ.copy()
for k in ('M22_NO_CQ','M23_NO_RATIO_CALC','M23_LAYOUT_TRACE','M20_NO_PRUNE','M18_DEFER_IMAGES','M21_NO_SVG','M17_SLOW_TEXT'):
 env.pop(k,None)
def capture(label,bin,route,extra={}):
 png=out/(label+'.png')
 r=subprocess.run(['qemu-i386','-cpu','486',str(bin),'--trusted-network','--capture',base+route,str(png)],env=env|extra,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120)
 log=r.stdout.decode(errors='replace');(out/(label+'.log')).write_text(log)
 assert r.returncode==0 and png.exists(),(label,r.returncode,log[-3000:])
 return Image.open(png).convert('RGB').crop((0,28,800,462))
def same(a,b):return ImageChops.difference(a,b).getbbox() is None
try:
 for mode in ('block','grid'):
  def u(v):return 'm23/'+v+'-'+mode+'.html'
  numeric=capture('numeric-'+mode,new,u('numeric'))
  assert numeric.getpixel((20,40))==(32,176,64) and numeric.getpixel((20,84))==(224,32,32),('numeric ratio geometry',mode)
  for v in ('calculated','variables'):
   before=capture(v+'-'+mode+'-before',old,u(v))
   after=capture(v+'-'+mode+'-after',new,u(v))
   assert not same(before,numeric),('baseline already correct',v,mode)
   assert same(after,numeric),('calculated ratio differs from numeric equivalent',v,mode)
  disabled=capture('disabled-'+mode,new,u('calculated'),{'M23_NO_RATIO_CALC':'1'})
  assert same(disabled,capture('baseline-'+mode,old,u('calculated'))),'ablation differs'
  invalid=capture('invalid-'+mode,new,u('invalid'))
  none=capture('none-'+mode,new,u('none'))
  assert same(invalid,none),('unit-bearing operand accepted',mode)
  print('M23_RATIO',mode,'PASS',flush=True)
 a=capture('query-height-after',new,'m23/query-height.html')
 b=capture('query-height-before',old,'m23/query-height.html')
 assert same(a,b) and a.getpixel((20,60))==(32,176,64)
 assert 'M22 CASCADE_LAYOUT passes=3 converged=1' in (out/'query-height-before.log').read_text()
 assert 'M22 CASCADE_LAYOUT passes=2 converged=1' in (out/'query-height-after.log').read_text()
 c=capture('size-query-after',new,'m23/size-query.html')
 assert c.getpixel((20,20))==(32,176,64),'size query lost block axis'
 print('M23_CQ irrelevant height change no longer triggers third pass; size query preserved',flush=True)
 for case in ('simple','wikipedia-486','zen-214','flex-grid'):
  b=capture(case+'-before',old,case+'/index.html')
  a=capture(case+'-after',new,case+'/index.html')
  diff=ImageChops.difference(a,b).getbbox()
  if case in ('simple','flex-grid'):assert diff is None,('unexpected basic corpus pixel delta',case,diff)
  print('M23_CORPUS',json.dumps({'case':case,'difference_bbox':diff}),flush=True)
 print('M23_OK: typed numeric aspect ratios and real i486 viewport parity',flush=True)
finally:server.shutdown()
