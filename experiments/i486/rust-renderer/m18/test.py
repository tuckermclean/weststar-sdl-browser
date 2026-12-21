"""M18: distinguish completed raster bands, visible presentation and final pixels."""
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from collections import Counter
import os,sys,subprocess,threading,time,json,re
from PIL import Image,ImageChops

root,old,new,out=map(lambda x:Path(x).resolve(),sys.argv[1:])
out.mkdir(parents=True,exist_ok=True)
fixture=root/'m18';fixture.mkdir(exist_ok=True)
(fixture/'style.css').write_text('@import "nested.css"; body {margin: 8px; color: #142030; font-family: Helvetica,sans-serif}')
(fixture/'nested.css').write_text('h1 {color:#164582} p {font-size:16px}')
Image.new('RGB',(180,100),(209,50,91)).save(fixture/'slow.png')
(fixture/'delay.html').write_text('''<!doctype html><html><head><link rel="stylesheet" href="style.css"></head><body><h1>Intel 80486</h1><p>Readable text must arrive before the image.</p><img src="slow.png" width="180" height="100"><p>More document text after the delayed image.</p><div style="height:520px">Below the fold</div></body></html>''')
(fixture/'blank.html').write_text('<!doctype html><html><body style="margin:0"><div style="height:180px"></div><h1>First actually non-white band</h1><p>Rest of the document.</p></body></html>')
(fixture/'all-blank.html').write_text('<!doctype html><html><body style="margin:0"><div style="height:600px"></div></body></html>')
requests=[];gate=threading.Event();seen=threading.Event();held=False
class Handler(SimpleHTTPRequestHandler):
 def do_GET(self):
  requests.append((self.path,time.monotonic_ns()))
  if self.path.endswith('/slow.png'):
   if held:
    seen.set()
    if not gate.wait(35):self.send_error(504);return
   else:time.sleep(.65)
  super().do_GET()
 def log_message(self,*args):pass
server=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
base=f'http://127.0.0.1:{server.server_port}/'
env=os.environ.copy()
for k in ('M18_DEFER_IMAGES','M14_FULL_REDRAW','M15_PROFILE','M16_PROFILE','M17_SLOW_TEXT','M17_STATS'):env.pop(k,None)
def command(binary,args):return ['qemu-i386','-cpu','486',str(binary),'--trusted-network',*map(str,args)]
def run(label,binary,args,defer=False):
 start=len(requests);t=time.monotonic_ns()
 p=subprocess.run(command(binary,args),env=env|({'M18_DEFER_IMAGES':'1'} if defer else {}),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180)
 log=p.stdout.decode(errors='replace');(out/f'{label}.log').write_text(log)
 assert p.returncode==0,(label,log[-4000:])
 return log,Counter(k for k,_ in requests[start:]),(time.monotonic_ns()-t)//1000
def equal(a,b,label):
 d=ImageChops.difference(a.convert('RGB'),b.convert('RGB'))
 if d.getbbox():
  d.save(out/f'{label}-diff.png')
  raise AssertionError((label,d.getbbox()))
def timing(log,tag):
 a=re.search(r'M18 '+tag+r'_US (\d+)',log)
 return int(a[1]) if a else None
def crop(im):return im.crop((0,28,800,462))
white=Image.new('RGB',(800,434),'white')
def rawframes(dir):
 images=[]
 for f in sorted(dir.glob('*.rgba'),key=lambda f:int(f.stem)):
  im=Image.frombytes('RGBA',(800,480),f.read_bytes()).convert('RGB')
  im.save(f.with_suffix('.png'));f.unlink();images.append(im)
 return images
summary=[]
try:
 cases=[('simple','simple/index.html'),('wiki','wikipedia-486/index.html'),('zen','zen-214/index.html'),('flex','flex-grid/index.html'),('delayed','m18/delay.html'),('blank-band','m18/blank.html'),('all-blank','m18/all-blank.html')]
 for name,path in cases:
  url=base+path
  baseline=out/f'{name}-m17.png'
  log,old_get,old_us=run(name+'-m17',old,['--capture',url,baseline])
  expected=Image.open(baseline).convert('RGB')
  for mode in ('bands','deferred'):
   dest=out/f'{name}-{mode}';dest.mkdir()
   log,gets,wall=run(name+'-'+mode,new,['--m18-progress',dest,url],defer=mode=='deferred')
   frames=rawframes(dest);assert len(frames)>=1,(name,mode)
   equal(frames[-1],expected,f'{name}-{mode}-final')
   assert gets==old_get,(name,mode,gets,old_get)
   first=timing(log,'FIRST_PRESENT');final=timing(log,'FINAL_PRESENT')
   assert final is not None,(name,mode,log)
   rows_match=re.search(r'M18 FIRST_PRESENT_US \d+ rows=(\d+)',log)
   rows=int(rows_match[1]) if rows_match else None
   if first is not None:
    assert 0<first<=final and len(frames)>=2,(name,mode,log)
    # The just-completed band must contain nonuniform pixels, rather than
    # merely an almost-white flat fill (M17 renders some whites as 254).
    last_band=crop(frames[0]).crop((0,((rows-1)//128)*128,800,rows))
    assert any(lo!=hi for lo,hi in last_band.getextrema()),(name,mode,'uniform first band')
    if rows<434:
     equal(crop(frames[0]).crop((0,rows,800,434)),white.crop((0,rows,800,434)),name+'-unpainted')
    if mode=='bands':
     equal(crop(frames[0]).crop((0,0,800,rows)),crop(expected).crop((0,0,800,rows)),name+'-first-band')
   if name=='delayed':
    assert rows==128 and first is not None,(name,mode,log)
    assert log.count('M13 OPEN ')==(2 if mode=='deferred' else 1),(name,mode,log)
    if mode=='deferred':
     assert len(frames)==3 and timing(log,'PREVIEW_PRESENT') is not None,log
     assert log.index('M18 PREVIEW_PRESENT_US')<log.index('M13 IMAGE '),log
     assert ImageChops.difference(crop(frames[1]),crop(expected)).getbbox(),'image should change preview'
   if name=='blank-band':
    # Ensure the fixture itself really is flat above its first text.
    assert all(lo==hi for lo,hi in crop(expected).crop((0,0,800,128)).getextrema())
    assert rows==256 and log.count('M13 OPEN ')==1,(name,mode,rows,log)
   if name=='all-blank':
    assert first is None and len(frames)==1 and log.count('M13 OPEN ')==1,(name,mode,log)
   item=dict(case=name,mode=mode,first_present_us=first,final_present_us=final,first_rows=rows,preview_present_us=timing(log,'PREVIEW_PRESENT'),wall_us=wall,baseline_capture_wall_us=old_us,requests=dict(gets),final_pixel_parity=True)
   summary.append(item);print('M18_CASE',json.dumps(item),flush=True)
   (out/'summary.json').write_text(json.dumps(summary,indent=2))
 # Scroll path has to stay identical to M17, not just the initial view.
 for name,path in cases[:4]:
  a=out/f'{name}-old-scroll';b=out/f'{name}-new-scroll'
  run(name+'-old-scroll',old,['--m15-scroll',a,base+path])
  run(name+'-new-scroll',new,['--m15-scroll',b,base+path])
  for f in a.glob('*.ppm'):
   assert f.read_bytes()==(b/f.name).read_bytes(),(name,f.name)
  assert len(list(a.glob('*.ppm')))==22
  for f in list(a.glob('*.ppm'))+list(b.glob('*.ppm')):f.unlink()
  print('M18_SCROLL_PARITY',name,22,flush=True)

 # Live display verification (not just a Rust callback). A server gate holds
 # the image response until the X server's framebuffer is independently read.
 # Complete provisional content should already be there at that exact point.
 held=True;seen.clear();gate.clear()
 log_path=out/'x11-live.log'
 with log_path.open('wb') as log:
  start=time.monotonic_ns()
  proc=subprocess.Popen(command(new,['--x11',base+'m18/delay.html']),env=env|{'M18_DEFER_IMAGES':'1'},stdout=log,stderr=log)
  try:
   assert seen.wait(30),log_path.read_text()
   def wait_for(pattern,seconds=20):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
     value=log_path.read_text()
     if pattern in value:return value
     assert proc.poll() is None,value
     time.sleep(.05)
    raise AssertionError((pattern,log_path.read_text()))
   wait_for('M18 PREVIEW_PRESENT_US')
   assert 'M18 FINAL_PRESENT_US' not in log_path.read_text()
   tree=subprocess.check_output(['xwininfo','-root','-tree'],text=True)
   m=re.search(r'(0x[0-9a-f]+) "Stele / Weststar M13"',tree)
   assert m,tree
   def shot(label):
    path=out/(label+'.png')
    subprocess.run(['import','-window',m[1],str(path)],check=True,timeout=10)
    return Image.open(path).convert('RGB')
   preview=shot('x11-while-image-blocked')
   equal(crop(preview),crop(Image.open(out/'delayed-deferred'/'1.png')),'live-preview')
   observed=(time.monotonic_ns()-start)//1000
   gate.set()
   logtext=wait_for('M18 FINAL_PRESENT_US')
   final=shot('x11-final')
   equal(crop(final),crop(Image.open(out/'delayed-m17.png')),'live-final')
   evidence=dict(observed_provisional_frame_before_image_response=True,screen_read_us=observed,first_present_us=timing(logtext,'FIRST_PRESENT'),preview_present_us=timing(logtext,'PREVIEW_PRESENT'),final_present_us=timing(logtext,'FINAL_PRESENT'),final_pixel_parity=True)
   (out/'live.json').write_text(json.dumps(evidence,indent=2));print('M18_LIVE',json.dumps(evidence),flush=True)
  finally:
   gate.set();proc.terminate()
   try:proc.wait(5)
   except subprocess.TimeoutExpired:proc.kill();proc.wait()
 print('M18_OK: byte-identical final pixels and scrolling; independent real X11 readback before delayed image response',flush=True)
finally:
 gate.set();server.shutdown()
 (out/'requests.json').write_text(json.dumps(requests,indent=2))
