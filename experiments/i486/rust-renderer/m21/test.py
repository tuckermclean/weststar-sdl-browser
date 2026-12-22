"""M21: verify native SVG, image bounds and M20 parity with restoring toggle."""
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from PIL import Image,ImageChops
import os,sys,subprocess,threading,re,json
root,old,new,out=map(lambda x:Path(x).resolve(),sys.argv[1:])
out.mkdir(parents=True,exist_ok=True)
fixture=root/'m21';fixture.mkdir(exist_ok=True)
(fixture/'green.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48"><rect x="4" y="4" width="40" height="40" fill="#109020"/></svg>')
(fixture/'large.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24"><!--'+'x'*270000+'--><rect width="24" height="24" fill="red"/></svg>')
(fixture/'bad.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24"><path d="M ??? Q 10"/></svg>')
(fixture/'icons.html').write_text('''<!doctype html><html><head><style>body{margin:0;background:white}.icon{position:absolute;top:10px;}
#red {left:10px;color:#d02030} #green{left:100px} #blue{left:190px} #link{left:280px;display:block;width:48px;height:48px}
#oversize{left:370px} #bad{left:460px} </style></head><body>
<svg id="red" class="icon" width="48" height="48" viewBox="0 0 24 24" fill="currentColor"><path d="M2 2 H22 V22 H2 Z"/></svg>
<img id="green" class="icon" width="48" height="48" src="green.svg">
<svg id="blue" class="icon" width="48" height="48" viewBox="0 0 24 24"><defs><clipPath id="clip"><rect x="4" y="4" width="16" height="16"/></clipPath></defs><g clip-path="url(#clip)"><path fill="#2030d0" d="M0 0 H24 V24 H0 Z"/></g></svg>
<a id="link" class="icon" href="#anchor"><svg width="48" height="48" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" fill="#cd7900"/></svg></a>
<img id="oversize" class="icon" width="24" height="24" src="large.svg"><img id="bad" class="icon" width="24" height="24" src="bad.svg">
<div style="position:absolute;top:800px" id="anchor">Anchor</div><div style="position:absolute;top:1400px">End</div></body></html>''')
requests=[]
class H(SimpleHTTPRequestHandler):
 def do_GET(self): requests.append(self.path);super().do_GET()
 def log_message(self,*args):pass
server=ThreadingHTTPServer(('127.0.0.1',0),partial(H,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
base=f'http://127.0.0.1:{server.server_port}/';env=os.environ.copy()
for k in ('M19_CSS_BUDGET_KIB','M20_DOC_BUDGET_KIB','M20_NO_PRUNE','M18_DEFER_IMAGES','M21_NO_SVG','M21_LAYOUT_DIAG'):env.pop(k,None)
def run(label,bin,*args,no_svg=False):
 p=subprocess.run(['qemu-i386','-cpu','486',str(bin),'--trusted-network',*map(str,args)],env=env|({'M21_NO_SVG':'1'} if no_svg else {}),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120)
 log=p.stdout.decode(errors='replace');(out/(label+'.log')).write_text(log)
 assert p.returncode==0,(label,p.returncode,log[-4000:])
 return log
def diff(a,b):return ImageChops.difference(Image.open(a).convert('RGB'),Image.open(b).convert('RGB'))
try:
 for n in ['simple','wikipedia-486','zen-214','flex-grid']:
  expected=out/(n+'-old.png');fallback=out/(n+'-fallback.png');actual=out/(n+'-svg.png')
  u=base+n+'/index.html'
  run(n+'-old',old,'--capture',u,expected)
  run(n+'-fallback',new,'--capture',u,fallback,no_svg=True)
  assert diff(expected,fallback).getbbox() is None,(n,'fallback changed pixels')
  log=run(n+'-svg',new,'--capture',u,actual)
  changed=diff(expected,actual).getbbox() is not None
  if n in ('simple','flex-grid'):assert not changed,(n,'SVG-free page changed pixels')
  print('M21_CORPUS',json.dumps(dict(case=n,fallback_parity=True,svg_changed_pixels=changed,external_svg_count=log.count('M21 SVG IMAGE '))),flush=True)
 u=base+'m21/icons.html'
 expected=out/'icons-before.png';fallback=out/'icons-fallback.png';actual=out/'icons-after.png'
 run('icons-old',old,'--capture',u,expected)
 run('icons-fallback',new,'--capture',u,fallback,no_svg=True)
 assert diff(expected,fallback).getbbox() is None
 log=run('icons-svg',new,'--capture',u,actual)
 assert 'M21 SVG IMAGE ' in log and 'green.svg' in log and 'M21 SVG REJECT source bytes=' in log,log
 im=Image.open(actual).convert('RGB')
 colors=[('inline-currentColor',(10,38,58,86),lambda r,g,b:r>120 and r>g*2 and r>b*2),('external-green',(100,38,148,86),lambda r,g,b:g>80 and g>r*2 and g>b*2),('clipped-blue',(190,38,238,86),lambda r,g,b:b>120 and b>r*2 and b>g*2),('linked-orange',(280,38,328,86),lambda r,g,b:r>120 and g>55 and b<60)]
 for name,rect,pred in colors:
  count=sum(pred(*pixel) for pixel in im.crop(rect).getdata())
  assert count>100,(name,count,rect,log)
  print('M21_ICON',name,count,flush=True)
 log=run('svg-link',new,'--m19-follow',u,'304','34',out/'svg-link.png')
 assert '#anchor' in log and int(re.search(r'M19 FOLLOW SCROLL (\d+)',log)[1])>400,log
 print('M21_OK: actual vector pixels, external SVG bounds, SVG link navigation, switch-off frozen parity',flush=True)
finally:
 server.shutdown();(out/'requests.json').write_text(json.dumps(requests,indent=2))
