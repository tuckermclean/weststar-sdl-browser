"""Independent Chrome reference with page JavaScript disabled BEFORE navigation.
Not a target runtime dependency. Public sites only; no authenticated profile.
"""
from contextlib import contextmanager
import errno
from pathlib import Path
import sys,subprocess,tempfile,shutil,os,time,json,base64,urllib.request
import websocket
import csv
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
browser=next((p for x in ('google-chrome','google-chrome-stable','chromium','chromium-browser') if (p:=shutil.which(x))),None)
if not browser:
 print('M21_REFERENCE unavailable: Chromium not installed');sys.exit(0)
cases=[('github-home','https://github.com/'),('github-repository','https://github.com/tuckermclean/weststar-sdl-browser'),('google-news','https://news.google.com/')]

@contextmanager
def chrome_profile():
 profile = tempfile.mkdtemp(prefix='m21-chrome-')
 try:
  yield profile
 finally:
  # A Chrome helper can finish a profile write after the browser exits.
  for attempt in range(6):
   try:
    shutil.rmtree(profile)
    break
   except OSError as error:
    if error.errno != errno.ENOTEMPTY or attempt == 5:
     raise
    time.sleep(0.1 * 2**attempt)


with chrome_profile() as profile:
 p=subprocess.Popen([browser,'--headless=new','--hide-scrollbars','--no-sandbox','--disable-dev-shm-usage','--no-first-run','--disable-extensions','--disable-background-networking','--remote-debugging-port=0','--remote-allow-origins=*','--user-data-dir='+profile,'about:blank'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 ws=None
 try:
  portfile=Path(profile)/'DevToolsActivePort'
  for _ in range(200):
   if portfile.exists():break
   if p.poll() is not None:raise RuntimeError('Chrome failed to start')
   time.sleep(.1)
  port=portfile.read_text().splitlines()[0]
  targets=json.load(urllib.request.urlopen('http://127.0.0.1:'+port+'/json/list',timeout=5))
  ws=websocket.create_connection(next(t['webSocketDebuggerUrl'] for t in targets if t['type']=='page'),timeout=15)
  seq=0;events=[]
  def call(method,params=None):
   global seq
   seq+=1;request=seq
   ws.send(json.dumps({'id':request,'method':method,'params':params or {}}))
   while True:
    msg=json.loads(ws.recv())
    if msg.get('id')==request:
     if 'error' in msg:raise RuntimeError((method,msg['error']))
     return msg.get('result',{})
    if 'method' in msg:events.append(msg)
  def navigate(url):
   events.clear();result=call('Page.navigate',{'url':url})
   if result.get('errorText'):raise RuntimeError(result['errorText'])
   until=time.monotonic()+25
   while not any(e.get('method')=='Page.loadEventFired' for e in events) and time.monotonic()<until:
    ws.settimeout(1)
    try:events.append(json.loads(ws.recv()))
    except websocket.WebSocketTimeoutException:pass
   ws.settimeout(15)
   time.sleep(1.5)
  call('Page.enable');call('DOM.enable');call('CSS.enable');call('Network.enable')
  call('Emulation.setDeviceMetricsOverride',{'width':800,'height':434,'deviceScaleFactor':1,'mobile':False})
  call('Network.setUserAgentOverride',{'userAgent':'Stele/0.1'})
  call('Emulation.setScriptExecutionDisabled',{'value':True})
  navigate('data:text/html,<body><script>document.body.innerHTML%3D%22%3Cp%20id%3Dexecuted%3Ebad%3C/p%3E%22</script><p>Static</p>')
  doc=call('DOM.getDocument')['root']['nodeId']
  assert call('DOM.querySelector',{'nodeId':doc,'selector':'#executed'})['nodeId']==0
  for label,url in cases:
   try:
    navigate(url)
    shot=call('Page.captureScreenshot',{'format':'png','fromSurface':True})
    (out/(label+'-chromium-nojs.png')).write_bytes(base64.b64decode(shot['data']))
    props=['display','position','grid-template-columns','grid-template-rows','aspect-ratio','height','min-height','max-height','font-size','overflow-y']
    snap=call('DOMSnapshot.captureSnapshot',{'computedStyles':props})
    strings=snap['strings'];document=snap['documents'][0];nodes=document['nodes'];layout=document['layout']
    paths={};ordinals={}
    for i,parent in enumerate(nodes['parentIndex']):
     if nodes['nodeType'][i]!=1:continue
     parent_path=paths.get(parent,'')
     ordinals[parent]=ordinals.get(parent,0)+1
     tag=strings[nodes['nodeName'][i]].lower()
     paths[i]=f'{parent_path}/{tag}[{ordinals[parent]}]'
    with (out/(label+'-chromium.tsv')).open('w',newline='') as file:
     writer=csv.writer(file,delimiter='\t',lineterminator='\n',quoting=csv.QUOTE_NONE,escapechar='\\')
     writer.writerow(['path','tag','id','class','x','y','w','h']+props)
     def field(s):return s.replace('\t',' ').replace('\r',' ').replace('\n',' ')
     for i,n in enumerate(layout['nodeIndex']):
      if n not in paths:continue
      attrs=[strings[j] for j in nodes['attributes'][n]]
      attr=dict(zip(attrs[::2],attrs[1::2]))
      values=[strings[j] if j>=0 else '' for j in layout['styles'][i]]
      writer.writerow([paths[n],strings[nodes['nodeName'][n]].lower(),field(attr.get('id','')),field(attr.get('class','')),*layout['bounds'][i],*map(field,values)])
    info=call('Page.getLayoutMetrics')
    doc=call('DOM.getDocument')['root']['nodeId'];details={}
    for selector in ('header','main','h1','h2'):
     node=call('DOM.querySelector',{'nodeId':doc,'selector':selector})['nodeId']
     if not node:continue
     values=call('CSS.getComputedStyleForNode',{'nodeId':node})['computedStyle']
     style={v['name']:v['value'] for v in values if v['name'] in ('display','visibility','opacity','position','width','height','overflow','color','background-color')}
     try:style['box']=call('DOM.getBoxModel',{'nodeId':node})['model']['border']
     except RuntimeError:style['box']=None
     details[selector]=style
    result=dict(case=label,screenshot=True,script_execution_disabled=True,layout=info.get('cssContentSize'),elements=details)
    print('M21_REFERENCE',json.dumps(result),flush=True)
   except Exception as e:print('M21_REFERENCE',json.dumps(dict(case=label,error=str(e))),flush=True)
 except Exception as e:print('M21_REFERENCE_SETUP',repr(e),flush=True)
 finally:
  try:
   if ws:
    try:
     call('Browser.close')
    except (OSError, websocket.WebSocketException):
     # Chrome can close the socket before acknowledging shutdown.
     pass
    finally:
     ws.close()
  finally:
   try:p.wait(timeout=5)
   except subprocess.TimeoutExpired:
    p.terminate()
    try:p.wait(timeout=5)
    except subprocess.TimeoutExpired:p.kill();p.wait()
