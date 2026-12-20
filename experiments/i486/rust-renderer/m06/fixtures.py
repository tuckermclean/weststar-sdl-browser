"""Many contextual copies, plus the four moved types in one document."""
import hashlib,json,sys
from pathlib import Path
out=Path(sys.argv[1])
key="value-payloads"
html="""<!doctype html><meta charset=utf-8><style>
body{font:16px sans-serif;background:#f5f3ed}
section{margin:8px;border:2px solid #444;padding:6px}
.small{font-size:10px;color:#7a2211}.large{font-size:20px;color:#145da0}
.tile{font-size:calc(50% + 2em);width:clamp(10px,calc(75% - 2em),650px);
box-shadow:0.15em 3px 2px currentColor,2px 4px 1px #888;text-shadow:1px 1px currentColor;
display:grid;grid-template-columns:1fr 2fr;grid-template-areas:"hero hero" "one two";
background:linear-gradient(90deg,#dfe,#fff);transform:translateX(1px);
animation:spin 1s linear 2;transition:color 2s ease}
h2{grid-area:hero;margin:0}.one{grid-area:one}.two{grid-area:two}
@keyframes spin {from{color:red}to{color:blue}}
</style>"""+''.join(f'<section class="{k}"><div class="tile"><h2>Heading {i}</h2><span class="one">First</span><span class="two">Second</span></div></section>' for i in range(40) for k in ('small','large'))
manifest=out/"results/manifest.json";rows=json.loads(manifest.read_text())
assert all(x['id']!=key for x in rows)
folder=out/"rootfs/corpus"/key;folder.mkdir(parents=True,exist_ok=True)
data=html.encode();(folder/"index.html").write_bytes(data)
rows.append(dict(id=key,status="ready",real=False,input_sha256=hashlib.sha256(data).hexdigest(),html_bytes=len(data),css_bytes=0,predecoded_asset_bytes=0))
manifest.write_text(json.dumps(rows,indent=2))
