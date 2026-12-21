"""Mixed tagged inline records, rare controls, copied/sliced text and borrowed refs."""
import hashlib,json,sys
from pathlib import Path
out=Path(sys.argv[1]);key="inline-payloads"
html="""<!doctype html><meta charset=utf-8><style>
body{font:16px sans-serif;background:#f4f6ef}section{padding:8px;border:1px solid #555;margin:10px}
p::first-letter{font-size:24px;color:#872010;font-weight:bold}
span.big{font-size:21.5px;color:#2854a0;background-color:#ddedff;font-family:monospace}
span.narrow{font-stretch:condensed;font-weight:700;font-feature-settings:"kern" off;font-variation-settings:"wght" 650}
sup{vertical-align:super}input{width:110px;height:20px;background:#f3d8ef;border:2px solid #743e63}
textarea{width:125px;height:45px}button{width:90px;height:20px}
.multi{columns:2;column-gap:12px;width:680px}
</style>"""
for i in range(12):
    html+=f'''<section><p>Record {i} <b>bold</b> <i>italic</i> <span class="big">color <span class="narrow">font controls</span></span> <sup>rise</sup> <u>underline</u> <s>strike</s> <a href="#end">link</a></p>
<p>Inputs: <input value="value {i}"> <input placeholder="placeholder"> <button>Button {i}</button>
<input type=checkbox checked> <input type=radio checked> <progress max=10 value=4></progress> <meter min=0 max=10 value=6></meter> <textarea>Line 1
Line 2</textarea></p><p class="multi">Repeated inline <span class="big">colored text</span> with <b>weight</b> and <a href="#end">link</a> </p></section>'''
html+='<p id=end>End</p>'
manifest=out/"results/manifest.json";rows=json.loads(manifest.read_text())
assert key not in {x['id'] for x in rows}
folder=out/"rootfs/corpus"/key;folder.mkdir(parents=True,exist_ok=True)
data=html.encode();(folder/"index.html").write_bytes(data)
rows.append(dict(id=key,status="ready",real=False,input_sha256=hashlib.sha256(data).hexdigest(),html_bytes=len(data),css_bytes=0,predecoded_asset_bytes=0))
manifest.write_text(json.dumps(rows,indent=2))
