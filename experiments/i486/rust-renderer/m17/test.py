"""M17: compare frozen M16 and the direct bitmap path, at exact pixels."""
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
import subprocess, os, sys, threading, json, re, statistics, hashlib
from PIL import Image, ImageChops
root,old,new,out=map(lambda x:Path(x).resolve(),sys.argv[1:])
out.mkdir(parents=True,exist_ok=True)
fixture=root/'m17';fixture.mkdir(exist_ok=True)
# Distinct rows, alpha, overlaps and text across band boundaries.
body=''.join(f'<div style="height:39px;background:#{(i*8191+0x246831)%0xffffff:06x};color:white">Row {i} — scroll fidelity</div>' for i in range(100))
def case(name,contents,style=''):
 (fixture/f'{name}.html').write_text(f'<!doctype html><html><head><style>body{{margin:0}}{style}</style></head><body>{contents}</body></html>')
 return f'm17/{name}.html'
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
# A long, densely wrapped inline layout with unusual bitmap bearings,
# decorations, background rectangles, and baseline offsets.
specimen='Époque – WjQý Ç § 80486 <sup>high</sup> <sub>low</sub> <b>bold</b> <i>italic</i> <u>underlined</u> <s>struck</s> <span style="background:#fc8;color:#632;letter-spacing:-.5px">colored</span> <code>monospace</code> '
text_case=case('text-ink','<div style="width:410px;font-family:Helvetica,Arial,sans-serif;font-size:16px;line-height:1.1">'+''.join('<p style="margin:2px 0">'+specimen*3+'</p>' for i in range(40))+'</div>')
text_effects=case('text-effects','<div style="background:#efdfaa;width:520px"><p style="font-family:serif;font-size:32px;opacity:.4">'+specimen+'</p><p style="font-size:53px;overflow:hidden;height:31px;width:280px">'+specimen+'</p><p style="transform:rotate(8deg);font-size:24px;color:#822;text-shadow:3px 4px #aaa">'+specimen+'</p><p style="font-size:18px;line-height:.8">'+specimen*4+'</p></div>'+body)
requests=[]
class Handler(SimpleHTTPRequestHandler):
 def do_GET(self): requests.append(self.path);super().do_GET()
 def log_message(self,*args):pass
server=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start();base=f'http://127.0.0.1:{server.server_port}'
def run(label,binary,path,full=False,long=False,profile=False,slow=False):
 dest=out/label;dest.mkdir(exist_ok=True);env=os.environ.copy()
 if full:env['M14_FULL_REDRAW']='1'
 else:env.pop('M14_FULL_REDRAW',None)
 for key in ('M15_PROFILE','M16_PROFILE','M16_CULL_MARGIN','M17_STATS','M17_SLOW_TEXT'):env.pop(key,None)
 if profile:env.update(M15_PROFILE='1',M16_PROFILE='1',M17_STATS='1')
 if slow:env['M17_SLOW_TEXT']='1'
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
 opens=list(map(int,re.findall(r'M14 OPEN_US (\d+)',log)))
 assert len(opens)==1,(label,opens)
 return rows,dest,log,opens[0]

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

def perf(rows,open_us):
 vals=[r[2] for r in rows[1:] if r[1]>0]
 small=[r[2] for r in rows[1:] if 0<r[1]<=32]
 return {'first_raster_us':rows[0][2],'open_us':open_us,
         'open_plus_first_raster_us':open_us+rows[0][2],
         'median_us':statistics.median(vals) if vals else 0,
         'median_small_us':statistics.median(small) if small else None}
def stats(log):
 values=[tuple(map(int,m)) for m in re.findall(r'M17 TEXT blit=(\d+) clipped=(\d+) legacy=(\d+) skipped_lines=(\d+)',log)]
 assert values,'missing text instrumentation'
 return dict(zip(('blit','clipped','legacy','skipped_lines'),map(sum,zip(*values))))
def paint_stage(log):
 result=[];bands=[]
 for line in log.splitlines():
  if line.startswith('M16 PAINT '):
   b={k:int(v) for k,v in re.findall(r'(\w+)=(-?\d+)',line)}
   assert b['margin']==400,b
   bands.append(b)
  elif line.startswith('M14 SCROLL '):
   y,rows,us=map(int,re.search(r'y=(\d+) rows=(\d+) us=(\d+)',line).groups())
   if rows:
    assert bands
    result.append({'y':y,'rows':rows,'passes':len(bands),
        'total_ns':sum(b['total_ns'] for b in bands),'text_ns':sum(b['text_ns'] for b in bands)})
   bands=[]
 return result
try:
 results=[];failures=[]
 cases=[('plain',plain),('local',local),('filter',filter_case),('local-bg',localbg),
        ('fixed',fixed),('sticky',sticky),('root-bg',rootbg),('transform',xf),
        ('group',wide),('inline',inline),('far-ink',far),('negative-z',negative),
        ('simple','simple/index.html'),('wiki','wikipedia-486/index.html'),
        ('zen','zen-214/index.html'),('flex','flex-grid/index.html'),
        ('text-ink',text_case),('text-effects',text_effects)]
 for name,path in cases:
  long=name in ('wiki','zen','far-ink','text-ink')
  old_rows,old_out,old_log,old_open=run(f'{name}-m16',old,path,long=long)
  new_rows,new_out,new_log,new_open=run(f'{name}-m17',new,path,long=long)
  assert [r[:2] for r in old_rows]==[r[:2] for r in new_rows],name
  assert re.findall(r'M13 FRAME .*?height=(\d+) scroll=(\d+)',old_log)==re.findall(r'M13 FRAME .*?height=(\d+) scroll=(\d+)',new_log),name
  diff=parity(old_out,new_out,len(old_rows),f'{name}-default')
  if diff:failures.append((name,'M16 vs M17',diff))
  entry={'name':name,'path':path,'old':old_rows,'new':new_rows,
      'old_perf':perf(old_rows,old_open),'new_perf':perf(new_rows,new_open),'diffs':diff}
  if name in ('wiki','zen','text-ink'):
   # Force the old text route in the same binary to isolate the new work.
   slow_rows,slow_out,_,slow_open=run(f'{name}-slow',new,path,long=long,slow=True)
   slowdiff=parity(old_out,slow_out,len(old_rows),f'{name}-slow')
   if slowdiff:failures.append((name,'explicit fallback vs M16',slowdiff))
   entry['slow_perf']=perf(slow_rows,slow_open);entry['slow_diffs']=slowdiff
   prows,pout,plog,_=run(f'{name}-profile',new,path,long=long,profile=True)
   pdiff=parity(new_out,pout,len(prows),f'{name}-profile')
   if pdiff:failures.append((name,'profiling changed pixels',pdiff))
   entry['stats']=stats(plog);entry['profile']=paint_stage(plog)
   assert entry['stats']['blit']>0 and entry['stats']['skipped_lines']>0,(name,entry['stats'])
   assert entry['profile'],name
  results.append(entry)
  (out/'summary.json').write_text(json.dumps(results,indent=2))
  print('M17_CASE',json.dumps(entry),flush=True)
 (out/'failures.json').write_text(json.dumps(failures,indent=2))
 assert not failures,failures
 print('M17_OK: exact browser parity, forced legacy parity, real text fast-path counters; no global culling margin change',flush=True)
finally:
 server.shutdown();(out/'requests.json').write_text(json.dumps(requests,indent=2))
