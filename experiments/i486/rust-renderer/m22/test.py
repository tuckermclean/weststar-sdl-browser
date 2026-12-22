"""Exercise the GitHub CSS mechanisms independently of its JavaScript.
All pixels come from the real static i486 executable, without external networking.
"""
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from functools import partial
from PIL import Image,ImageChops
import os,sys,subprocess,threading,json,re
root,old,new,out=map(lambda s:Path(s).resolve(),sys.argv[1:])
out.mkdir(parents=True,exist_ok=True)
p=root/'m22';p.mkdir(exist_ok=True)
(p/'query.html').write_text("""<!doctype html><meta charset=utf-8><style>
body{margin:0;background:white}.query{container-type:inline-size;height:80px}
.small{width:220px}.wide{width:600px}.signal{width:80px;height:40px;background:#dc2020}
@container (width < 500px){.signal{background:#20b040}}
</style><div class="query small"><div class="signal"></div></div>
<div class="query wide"><div class="signal"></div></div>""")
# The exact mechanism used by modern navigation components: hidden generated
# bold text with zero height stabilizes width when selection changes.
common="""<!doctype html><meta charset=utf-8><style>
body{margin:0;background:white;font:16px sans-serif}
.row{display:flex;gap:4px}
.label{color:#1050c0;background:#d0e0f0;white-space:nowrap}
.reserve{font-weight:600;visibility:hidden;white-space:nowrap;height:0;display:block;color:#e02020}
</style>"""
(p/'generated.html').write_text(common+"""<style>.label[data-content]:before{
content:attr(data-content);font-weight:600;visibility:hidden;
white-space:nowrap;height:0;display:block;color:#e02020}</style>
<div class="row"><span class="label" data-content="Well-formed tab">Well-formed tab</span>
<span class="label" data-content="Next">Next</span></div>""")
(p/'explicit.html').write_text(common+"""<div class="row"><div class="label"><span class="reserve">Well-formed tab</span>Well-formed tab</div>
<div class="label"><span class="reserve">Next</span>Next</div></div>""")
# Visible non-empty block pseudo must still render, not be globally suppressed.
(p/'visible.html').write_text(common+"""<style>.label:before{
content:"AB";display:block;color:#e02020;height:24px}</style>
<div class="row"><span class="label">Next</span></div>""")
class H(SimpleHTTPRequestHandler):
 def log_message(self,*args):pass
server=ThreadingHTTPServer(('127.0.0.1',0),partial(H,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
base=f'http://127.0.0.1:{server.server_port}/'
env=os.environ.copy()
for k in ('M22_NO_CQ','M20_NO_PRUNE','M18_DEFER_IMAGES','M21_NO_SVG','M17_SLOW_TEXT'):
 env.pop(k,None)
def capture(label,binary,route,extra={}):
 png=out/(label+'.png')
 r=subprocess.run(['qemu-i386','-cpu','486',str(binary),'--trusted-network','--capture',base+route,str(png)],env=env|extra,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120)
 log=r.stdout.decode(errors='replace');(out/(label+'.log')).write_text(log)
 assert r.returncode==0 and png.exists(),(label,r.returncode,log[-3000:])
 return Image.open(png).convert('RGB'),log
def red(c):r,g,b=c;return r>150 and g<90 and b<90
def green(c):r,g,b=c;return g>120 and r<90 and b<110
def blue(c):r,g,b=c;return b>120 and r<80 and g<120
try:
 before,_=capture('query-before',old,'m22/query.html')
 after,log=capture('query-after',new,'m22/query.html')
 off,_=capture('query-disabled',new,'m22/query.html',{'M22_NO_CQ':'1'})
 assert red(before.getpixel((20,48))) and red(before.getpixel((20,128))), 'baseline did not prove missing query'
 assert green(after.getpixel((20,48))) and red(after.getpixel((20,128))),log
 assert ImageChops.difference(before,off).getbbox() is None,'query disable is not baseline'
 assert 'M22 CASCADE_LAYOUT passes=2 converged=1' in log,log
 print('M22_QUERY independent small and large containers: PASS',flush=True)
 oldgen,_=capture('generated-before',old,'m22/generated.html')
 gen,log=capture('generated-after',new,'m22/generated.html')
 ref,_=capture('generated-explicit',new,'m22/explicit.html')
 # Read the content area only, comparing an independently authored explicit
 # block against its CSS-generated equivalent. Require visible labels too.
 box=(0,28,800,160)
 gen=gen.crop(box);oldgen=oldgen.crop(box);ref=ref.crop(box)
 gen_red=sum(red(c) for c in gen.getdata());gen_blue=sum(blue(c) for c in gen.getdata())
 assert gen_red==0 and gen_blue>20,(gen_red,gen_blue,log)
 assert ImageChops.difference(gen,ref).getbbox() is None,'generated block differs from explicit flow'
 assert ImageChops.difference(gen,oldgen).getbbox() is not None,'baseline already matched; no reproduced failure'
 vis,_=capture('visible-generated',new,'m22/visible.html')
 assert sum(red(c) for c in vis.crop(box).getdata())>10,'visible pseudo was suppressed'
 print('M22_PSEUDO hidden width reservation, visible generated content and explicit flow: PASS',flush=True)
 for case in ('simple','wikipedia-486','zen-214','flex-grid'):
  b,_=capture(case+'-before',old,case+'/index.html')
  a,log=capture(case+'-after',new,case+'/index.html')
  diff=ImageChops.difference(a,b).getbbox()
  if case=='simple':assert diff is None,'simple regression'
  print('M22_CORPUS '+json.dumps({'case':case,'difference_bbox':diff,'passes':re.findall(r'M22 CASCADE_LAYOUT passes=(\d+)',log)}),flush=True)
 print('M22_OK measured container queries plus generated block flow',flush=True)
finally:server.shutdown()
