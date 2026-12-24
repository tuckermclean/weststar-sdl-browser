import base64, json, subprocess, time, urllib.request
from pathlib import Path
import websocket

root = Path.cwd()
profile = root / 'geometry38-reference-profile'
with (root / 'zen-chromium.log').open('wb') as log:
    process = subprocess.Popen(
        ['chromium', '--headless=new', '--no-sandbox', '--disable-gpu',
         '--no-first-run', '--disable-background-networking', '--hide-scrollbars',
         '--remote-debugging-port=0', '--remote-allow-origins=*',
         '--user-data-dir=' + str(profile), 'about:blank'],
        stdout=log, stderr=log)
    try:
        portfile = profile / 'DevToolsActivePort'
        for _ in range(200):
            if portfile.exists():
                break
            time.sleep(.05)
        port = portfile.read_text().splitlines()[0]
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/json/list') as result:
            targets = json.load(result)
        ws = websocket.create_connection(next(t['webSocketDebuggerUrl'] for t in targets
                                               if t['type'] == 'page'), timeout=10)
        seq = 0

        def call(method, params=None, event=None):
            global seq
            seq += 1
            ws.send(json.dumps(dict(id=seq, method=method, params=params or {})))
            response = None
            while response is None or event:
                msg = json.loads(ws.recv())
                if msg.get('id') == seq:
                    if 'error' in msg:
                        raise RuntimeError(msg)
                    response = msg.get('result', {})
                if event and msg.get('method') == event:
                    event = None
            return response

        call('Page.enable')
        call('Network.enable')
        call('Network.setBlockedURLs', {'urls': ['http://*', 'https://*']})
        call('Emulation.setDeviceMetricsOverride',
             {'width': 800, 'height': 434, 'deviceScaleFactor': 1, 'mobile': False})
        output = root.parent / 'geometry38' / 'reference'
        output.mkdir(exist_ok=True)
        name = root / 'zen-214.html'
        expression = """Object.fromEntries(['header','.design-selection','.zen-resources','.participation',
            '.requirements','footer','.requirements p:last-child'].map(s=>[s,Array.from(
            document.querySelector(s).getClientRects()).map(r=>[r.x,r.y,r.width,r.height])]))"""
        for w,h in [(1132,714),(1200,714),(1440,854),(1600,1108),(1920,1034),(2400,954)]:
            call('Emulation.setDeviceMetricsOverride',
                 {'width':w,'height':h,'deviceScaleFactor':1,'mobile':False})
            call('Page.navigate', {'url': name.as_uri()+'?w='+str(w)}, event='Page.loadEventFired')
            result = call('Runtime.evaluate', {'expression':expression,'returnByValue':True})
            print(w, json.dumps(result['result']['value']), flush=True)
            y = round(result['result']['value']['.participation'][0][1]) - 250
            call('Runtime.evaluate', {'expression': f'window.scrollTo(0,{y})'})
            time.sleep(.15)
            data = call('Page.captureScreenshot', {'format': 'png'})['data']
            (output / f'zen-214-{w}.png').write_bytes(base64.b64decode(data))
        ws.close()
    finally:
        process.terminate()
        process.wait(timeout=10)
