"""M16: compare M15, diagnostic default and opt-in culling at exact pixels."""
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
import subprocess, os, sys, threading, json, re, statistics, hashlib
from PIL import Image, ImageChops
root,old,new,out=map(lambda x:Path(x).resolve(),sys.argv[1:])
out.mkdir(parents=True,exist_ok=True)
fixture=root/'m16';fixture.mkdir(exist_ok=True)
# Distinct rows, alpha, overlaps and text across band boundaries.
body=''.join(f'<div style="height:39px;background:#{(i*8191+0x246831)%0xffffff:06x};color:white">Row {i} — scroll fidelity</div>' for i in range(100))
def case(name,contents,style=''):
 (fixture/f'{name}.html').write_text(f'<!doctype html><html><head><style>body{{margin:0}}{style}</style></head><body>{contents}</body></html>')
 return f'm16/{name}.html'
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
# A deliberately hard case: ordinary layout bounds do not necessarily
# contain shadows/outline/large negative decoration or positioned ink.
# Repaint at offsets well below their border boxes.
far=case('far-ink','<div style="position:absolute;top:1050px;left:30px;width:120px;height:45px;background:white;box-shadow:0 -280px 4px 2px #c302b4;outline:18px solid #44a">Far ink</div>'+body)
negative=case('negative-z','<div style="position:absolute;top:1060px;left:20px;width:240px;height:55px;background:#352;background-color:#fa0;z-index:-1">Negative z</div>'+body)
requests=[]
class Handler(SimpleHTTPRequestHandler):
 def do_GET(self): requests.append(self.path);super().do_GET()
 def log_message(self,*args):pass
server=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start();base=f'http://127.0.0.1:{server.server_port}'
def run(label,binary,path,full=False,long=False,profile=False,margin=None):
 dest=out/label;dest.mkdir(exist_ok=True);env=os.environ.copy()
 if full:env['M14_FULL_REDRAW']='1'
 else:env.pop('M14_FULL_REDRAW',None)
 for key in ('M15_PROFILE','M16_PROFILE','M16_CULL_MARGIN'):env.pop(key,None)
 if profile:env.update(M15_PROFILE='1',M16_PROFILE='1')
 if margin is not None:env['M16_CULL_MARGIN']=str(margin)
 cmd=['qemu-i386','-cpu','486',str(binary),'--trusted-network','--m15-scroll' if long else '--m14-scroll',str(dest),base+'/'+path]
 try:
  p=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env,timeout=300)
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

STAGES=('other','walk','stack','block','inline','layout','text','marker','image','effect','defer')
def parse_profile(log,rows):
 bands=[];frames=[]
 for line in log.splitlines():
  if line.startswith('M16 PAINT '):
   b={k:int(v) for k,v in re.findall(r'(\w+)=(-?\d+)',line)}
   assert b['margin']==400 and b['total_ns']>0,b
   assert sum(b[f'{k}_ns'] for k in STAGES)==b['total_ns'],b
   bands.append(b)
  elif line.startswith('M14 SCROLL '):
   frame=dict(zip(('y','rows','us'),map(int,re.search(r'y=(\d+) rows=(\d+) us=(\d+)',line).groups())))
   assert bool(frame['rows'])==bool(bands),(frame,bands)
   combined={k:sum(b[k] for b in bands) for k in ('total_ns','culled','own_off',*(f'{s}_{m}' for s in STAGES for m in ('ns','n')))}
   combined.update(frame,passes=len(bands),bands=bands)
   frames.append(combined);bands=[]
 assert len(frames)==len(rows) and not bands
 return frames
def speed(rows):
 # For identical sequences, compare median over nonzero-scroll/paint frames.
 frames=[r[2] for r in rows[1:] if r[1]>0]
 return round(statistics.median(frames),1) if frames else 0
try:
 results=[];failures=[];margin_failures=[]
 cases=[('plain',plain),('local',local),('filter',filter_case),('local-bg',localbg),
        ('fixed',fixed),('sticky',sticky),('root-bg',rootbg),('transform',xf),
        ('group',wide),('inline',inline),('far-ink',far),('negative-z',negative),
        ('simple','simple/index.html'),('wiki','wikipedia-486/index.html'),
        ('zen','zen-214/index.html'),('flex','flex-grid/index.html')]
 for name,path in cases:
  long=name in ('wiki','zen','far-ink')
  old_rows,old_out,_=run(f'{name}-m15',old,path,long=long)
  base_rows,base_out,_=run(f'{name}-default',new,path,long=long)
  tight_rows,tight_out,_=run(f'{name}-margin64',new,path,long=long,margin=64)
  assert [r[:2] for r in old_rows]==[r[:2] for r in base_rows]==[r[:2] for r in tight_rows],name
  control=parity(old_out,base_out,len(old_rows),f'{name}-control')
  tight=parity(old_out,tight_out,len(old_rows),f'{name}-margin64')
  if control:failures.append((name,'default pixel parity',control))
  if tight:margin_failures.append((name,tight))
  entry={'name':name,'path':path,'old':old_rows,'default':base_rows,'tight':tight_rows,
      'm15_median_us':speed(old_rows),'default_median_us':speed(base_rows),
      'margin64_median_us':speed(tight_rows),'control_diffs':control,'margin64_diffs':tight}
  if name in ('plain','wiki','zen'):
   prows,pout,log=run(f'{name}-profile',new,path,long=long,profile=True)
   pdiff=parity(base_out,pout,len(prows),f'{name}-profile')
   if pdiff:failures.append((name,'profiling changed pixels',pdiff))
   profile=parse_profile(log,prows)
   (out/f'{name}-profile.json').write_text(json.dumps(profile,indent=2))
   sample=[p for p in profile if p['rows']>0 and (p['rows']<=32 or p['y']==0)]
   for p in sample:
    slim={k:round(p[f'{k}_ns']/1e6,3) for k in STAGES}
    print('M16_STAGE',json.dumps({'name':name,'y':p['y'],'rows':p['rows'],'passes':p['passes'],
      'total_ms':round(p['total_ns']/1e6,3),'walk_n':p['walk_n'],'culled':p['culled'],
      'own_off':p['own_off'],'inline_n':p['inline_n'],'text_n':p['text_n'],'exclusive_ms':slim}),flush=True)
  results.append(entry)
  (out/'summary.json').write_text(json.dumps(results,indent=2))
  print('M16_CASE',json.dumps(entry),flush=True)
 (out/'failures.json').write_text(json.dumps(failures,indent=2))
 (out/'margin64-failures.json').write_text(json.dumps(margin_failures,indent=2))
 assert not failures,failures
 print('M16_OK: default pixel parity and exclusive profile accounting; margin64 remains experimental',flush=True)
 print('M16_MARGIN64',json.dumps({'cases':len(cases),'mismatched_cases':[x[0] for x in margin_failures],
   'mismatched_frames':sum(len(x[1]) for x in margin_failures)}),flush=True)
finally:
 server.shutdown();(out/'requests.json').write_text(json.dumps(requests,indent=2))
