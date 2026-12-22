from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from functools import partial
from collections import Counter
from PIL import Image,ImageChops
import sys,os,subprocess,threading,re,time,json
root,old,new,out=map(lambda x:Path(x).resolve(),sys.argv[1:])
out.mkdir(parents=True,exist_ok=True)
fixture=root/'m19';fixture.mkdir(exist_ok=True)
Image.new('RGB',(70,38),(30,170,210)).save(fixture/'link.png')
(fixture/'links.html').write_text('''<!doctype html><html><head><style>
body{margin:0;font:16px Helvetica,sans-serif} .block{position:absolute;display:block;width:150px;height:45px;background:#ecbba1;padding:8px}
#target{position:absolute;top:900px;left:10px;background:#dec}
#other{position:absolute;top:1500px}
#end{position:absolute;top:2100px} </style></head><body>
<a class="block" style="left:10px;top:10px" href="#target">Block link</a>
<div style="position:absolute;left:10px;top:100px"><a href="#target"><span>Inline link</span></a></div>
<a style="position:absolute;left:250px;top:10px" href="#target"><img src="link.png" width="70" height="38"></a>
<a class="block" style="left:10px;top:170px" href="#caf%C3%A9">Encoded ID</a>
<a class="block" style="left:250px;top:170px" href="#legacy">Named anchor</a>
<a class="block" style="left:10px;top:250px" href="destination.html#dest">Cross document</a>
<a class="block" style="left:250px;top:250px" href="#target">Covered</a><div style="position:absolute;left:250px;top:250px;width:168px;height:58px;background:#abc;z-index:9">Not a link</div>
<h1 id="target">Target at 900</h1><div id="other"><a id="café">Encoded target</a><a name="legacy">Legacy target</a></div><p id="end">End</p></body></html>''')
(fixture/'destination.html').write_text('<!doctype html><div style="height:900px">Start</div><h1 id="dest">Destination</h1><div style="height:600px">End</div>')
(fixture/'rtl.html').write_text('<!doctype html><html dir="rtl"><body><h1>العربية עברית ABC</h1><p style="direction:rtl">مرحبا بالعالم <a href="links.html">نجاة</a></p><p style="direction:ltr">Ordinary English still visible</p></body></html>')
(fixture/'vertical.html').write_text('<!doctype html><html><body><div style="writing-mode:vertical-rl;height:220px">縦書き Japanese text ABC</div><div style="writing-mode:vertical-lr;direction:rtl">עברית vertical</div><h1>Browser survives</h1></body></html>')
(fixture/'bad.css').write_text('body{background:red}')
(fixture/'large.css').write_text('/*'+'x'*530000+'*/ body{background:rgb(25,80,125)}')
(fixture/'styles.html').write_text('<!doctype html><link rel="stylesheet" href="bad.css"><link rel="stylesheet" href="missing.css"><link rel="stylesheet" href="large.css"><link rel="stylesheet" href="large.css" media="print"><h1>Styles test</h1>')
requests=[]
class H(SimpleHTTPRequestHandler):
 def do_GET(self):requests.append(self.path);super().do_GET()
 def guess_type(self,path):
  if path.endswith('bad.css'):return 'text/html'
  return super().guess_type(path)
 def log_message(self,*args):pass
server=ThreadingHTTPServer(('127.0.0.1',0),partial(H,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start();base=f'http://127.0.0.1:{server.server_port}/'
env=os.environ.copy()
for k in ('M19_CSS_BUDGET_KIB','M20_DOC_BUDGET_KIB','M20_NO_PRUNE','M18_DEFER_IMAGES','M14_FULL_REDRAW','M17_SLOW_TEXT'):env.pop(k,None)
def cmd(bin,*args):return ['qemu-i386','-cpu','486',str(bin),'--trusted-network',*map(str,args)]
def run(label,bin,*args,ok=True,extra=None):
 p=subprocess.run(cmd(bin,*args),env=env|(extra or {}),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120)
 log=p.stdout.decode(errors='replace');(out/(label+'.log')).write_text(log)
 if ok:assert p.returncode==0,(label,p.returncode,log[-3000:])
 return p.returncode,log
def equal(a,b):
 d=ImageChops.difference(Image.open(a).convert('RGB'),Image.open(b).convert('RGB'))
 assert d.getbbox() is None,(a,b,d.getbbox())
try:
 for n in ['simple','wikipedia-486','zen-214','flex-grid']:
  a=out/(n+'-old.png');b=out/(n+'-new.png')
  run(n+'-old',old,'--capture',base+n+'/index.html',a)
  run(n+'-new',new,'--capture',base+n+'/index.html',b);equal(a,b)
  print('M19_PARITY',n,flush=True)
 url=base+'m19/links.html'
 run('links',new,'--capture',url,out/'links.png')
 points=[('block',145,30,'#target'),('inline',23,108,'#target'),('image',280,28,'#target'),('encoded',145,190,'#caf%C3%A9'),('legacy',380,190,'#legacy'),('cross',140,270,'destination.html#dest')]
 for label,x,y,suffix in points:
  start=len(requests)
  _,log=run(label,new,'--m19-follow',url,x,y,out/(label+'.png'))
  assert 'M19 FOLLOW ' in log and suffix in log,(label,log)
  m=re.search(r'M19 FOLLOW SCROLL (\d+)',log)
  assert m and int(m[1])>400,(label,log)
  assert requests[start:].count('/m19/links.html')==1,(label,requests[start:])
  if label!='cross':assert '/m19/destination.html' not in requests[start:],(label,requests[start:])
  print('M19_LINK',label,'scroll',m[1],flush=True)
 _,log=run('covered',new,'--hit',url,320,270)
 assert 'M13 LINK None' in log,log
 for n in ['rtl','vertical']:
  rc,log=run(n+'-old',old,'--capture',base+'m19/'+n+'.html',out/(n+'-old.png'),ok=False)
  _,newlog=run(n,new,'--capture',base+'m19/'+n+'.html',out/(n+'.png'))
  print('M19_TEXT',n,'old_rc',rc,'new_rc',0,'fallback', 'M19 TEXT FALLBACK' in newlog,flush=True)
 _,log=run('css-default',new,'--capture',base+'m19/styles.html',out/'css-default.png',extra={'M19_CSS_BUDGET_KIB':'512'})
 for why in ['mime=','status=404','budget','SKIP media=print']:assert why in log,(why,log)
 _,log=run('css-larger',new,'--capture',base+'m19/styles.html',out/'css-larger.png',extra={'M19_CSS_BUDGET_KIB':'2048'})
 assert 'M19 CSS ACCEPT' in log and 'large.css' in log,log
 # Actual X11 click into blank padding of a block anchor, not a text glyph.
 with (out/'x11.log').open('wb') as f:
  p=subprocess.Popen(cmd(new,'--x11',url),env=env,stdout=f,stderr=f)
  try:
   def wait(pattern):
    deadline=time.monotonic()+25
    while time.monotonic()<deadline:
     s=(out/'x11.log').read_text()
     if pattern in s:return s
     assert p.poll() is None,s
     time.sleep(.05)
    raise AssertionError((pattern,(out/'x11.log').read_text()))
   wait('M18 FINAL_PRESENT_US')
   wins=subprocess.check_output(['xdotool','search','--name','Stele / Weststar M13'],text=True).split()
   assert wins
   subprocess.run(['xdotool','mousemove','--window',wins[-1],'145','58','click','1'],check=True)
   found=wait('M19 ANCHOR #target y=')
   anchor_y=int(re.search(r'M19 ANCHOR #target y=(\d+)',found)[1]);assert anchor_y>400
   wait(f'M13 PAINT scroll={anchor_y}')
   subprocess.run(['import','-window',wins[-1],str(out/'x11-after-anchor.png')],check=True,timeout=10)
   print('M19_X11_CLICK_OK',flush=True)
  finally:
   p.terminate()
   try:p.wait(5)
   except subprocess.TimeoutExpired:p.kill();p.wait()
 print('M19_OK: navigation, RTL/vertical survival, CSS reasons, pixel parity',flush=True)

 # The old HTML threshold rejected successful HTTP status 200 even for
 # documents whose visible content was tiny. No truncation is permitted.
 (fixture/'large-doc.html').write_text('<!doctype html><html><head><script>'+'/*'+'z'*1250000+'*/</script></head><body><h1 style="color:rgb(20,80,140)">Document survived</h1><p>Tail after 1 MiB</p></body></html>')
 rc,log=run('large-doc-old',old,'--capture',base+'m19/large-doc.html',out/'large-doc-old.png',ok=False)
 assert rc!=0 and 'status=200' in log and 'bytes=' in log,log
 _,log=run('large-doc-new',new,'--capture',base+'m19/large-doc.html',out/'large-doc-new.png')
 assert int(re.search(r'M13 DOCUMENT .* bytes=(\d+)',log)[1])>1048576,log
 im=Image.open(out/'large-doc-new.png').convert('RGB').crop((0,28,800,462))
 assert any(lo!=hi for lo,hi in im.getextrema()),'large document body is missing'
 rc,log=run('large-doc-low-budget',new,'--capture',base+'m19/large-doc.html',out/'large-doc-low.png',ok=False,extra={'M20_DOC_BUDGET_KIB':'1024'})
 assert rc!=0 and 'exceeds HTML budget=1048576 bytes (HTTP 200)' in log,log

 # A large utility sheet with absent selectors plus unavoidable global
 # selectors, pseudo conditions and repeated cascade references.
 (fixture/'reuse-a.css').write_text('.paint {background:#e33} .paint:has(.child){border:4px solid #236} .paint:not(.absent){color:#120} .paint:is(.paint,.missing){padding:12px} .paint::before{content:"prefix "} :root{--ink:#321} .child{color:var(--ink)}'+''.join(f'.absent{i} #missing{i} {{ color: rgb(10,20,30); padding: 6px }}' for i in range(4500)))
 (fixture/'reuse-b.css').write_text('.paint{background:#33e} .child{font-size:20px}')
 (fixture/'reuse.html').write_text('<!doctype html><link rel="stylesheet" href="reuse-a.css"><link rel="stylesheet" href="reuse-b.css"><link rel="stylesheet" href="reuse-a.css"><div class="paint"><span class="child">Cascade proof</span></div>')
 u=base+'m19/reuse.html'
 start=len(requests)
 _,log=run('reuse-old',old,'--capture',u,out/'reuse-old.png',extra={'M19_CSS_BUDGET_KIB':'2048'})
 assert requests[start:].count('/m19/reuse-a.css')==2,(requests[start:],log)
 start=len(requests)
 _,log=run('reuse-new',new,'--capture',u,out/'reuse-new.png')
 assert requests[start:].count('/m19/reuse-a.css')==1,(requests[start:],log)
 assert 'M20 CSS REUSE ' in log,log
 counts=re.search(r'M20 CSS rules=(\d+) retained=(\d+) reused=(\d+) pruning=(\d+)',log)
 assert counts,log
 a,b,reused,active=map(int,counts.groups());assert a-b>=4500 and reused==1 and active==1,(a,b,reused,active,log)
 equal(out/'reuse-old.png',out/'reuse-new.png')
 _,log=run('reuse-unpruned',new,'--capture',u,out/'reuse-unpruned.png',extra={'M20_NO_PRUNE':'1'})
 equal(out/'reuse-new.png',out/'reuse-unpruned.png')
 print('M20_PRUNE',json.dumps(dict(rules=a,retained=b,reused=reused,final_rgb_parity=True)),flush=True)
 # Real corpus parity with pruning disabled (same resource budgets).
 for n in ['simple','wikipedia-486','zen-214','flex-grid']:
  path=out/(n+'-unpruned.png')
  run(n+'-unpruned',new,'--capture',base+n+'/index.html',path,extra={'M20_NO_PRUNE':'1'})
  equal(out/(n+'-new.png'),path)
 print('M20_OK: bounded larger documents, exact CSS cascade parity, repeated-sheet reuse, navigation regressions',flush=True)
finally:
 server.shutdown()
 (out/'requests.json').write_text(json.dumps(requests,indent=2))
