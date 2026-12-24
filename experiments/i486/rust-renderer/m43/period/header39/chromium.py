import base64, json, subprocess, time, urllib.request
from pathlib import Path
import websocket

root = Path.cwd()
profile = root / 'header39-reference-profile'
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
        output = root.parent / 'header39'
        for name,w,h,dpr in [('800-50',1600,1108,0.5),('1440-100',1440,854,1),('800-100',800,554,1)]:
            call('Emulation.setDeviceMetricsOverride',
                 {'width':w,'height':h,'deviceScaleFactor':dpr,'mobile':False})
            call('Page.navigate', {'url': (root / 'zen-214.html').as_uri()+'?w='+name},
                 event='Page.loadEventFired')
            style = call('Runtime.evaluate', {'expression': '''(() => {
                const header = document.querySelector('header'), s = getComputedStyle(header);
                return [header.clientWidth, header.clientHeight, s.padding, s.boxShadow,
                    s.backgroundImage, s.backgroundSize, s.backgroundPosition];
            })()''', 'returnByValue': True})
            print(name, style['result']['value'], flush=True)
            for suffix in ['', '-no-shadow']:
                if suffix:
                    call('Runtime.evaluate', {'expression': 'document.querySelector("header").style.boxShadow="none"'})
                data = call('Page.captureScreenshot', {'format':'png'})['data']
                (output / f'chrome-{name}{suffix}.png').write_bytes(base64.b64decode(data))
        ws.close()
    finally:
        process.terminate()
        process.wait(timeout=10)
