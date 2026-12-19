#!/usr/bin/env python3
"""Add authored text fixtures to the same real-page corpus (no images/fonts copied)."""
import hashlib,json,sys
from pathlib import Path
root=Path(sys.argv[1]);manifest=root/"manifest.json"
rows=json.loads(manifest.read_text())
style='''html,body{margin:0;padding:0;background:#fff;color:#202020}body{padding:20px;font:16px serif}h1{font: bold 28px serif;margin:0 0 12px}h2{font: bold 20px sans-serif;margin:16px 0 4px}p{margin:4px 0} .sans{font-family:Arial,sans-serif}.mono{font-family:Courier,monospace}.sample{width:350px;border:1px solid #ccc;padding:8px}'''
sample='The quick brown fox jumps over the lazy dog. A little typography goes a long way. “Čaša, šećer, đak, žito” — Café.'
fixtures={
 "type-specimen":("Typography: serif, sans-serif and mono",f'<h1>Typography on a 486</h1><h2>Serif / 16px</h2><p>{sample}</p><p><b>Bold text.</b> <i>Italic text.</i> iiiiii WWWWWW</p><h2>Sans-serif / 12 and 16px</h2><p class="sans" style="font-size:12px">{sample}</p><p class="sans">{sample}</p><h2>Monospace / 16px</h2><p class="mono">The quick brown fox. iiiiii WWWWWW</p><h2>Wrapping / 350px</h2><div class="sample">{sample} {sample}</div>'),
 "type-justify":("Typography: justification and size handling",f'<h1>Justified, proportional text</h1><div class="sample" style="text-align:justify">{sample} {sample} {sample}</div><h2>Zero, fractional and oversized text</h2><p><span style="font-size:0">Zero-size</span><span style="font-size:0.5px">Small</span> Normal text.</p><p style="font-size:170px">Large</p>')
}
for key,(title,body) in fixtures.items():
 dst=root/key;dst.mkdir(exist_ok=True)
 b=('<!doctype html><html><head><meta charset="utf-8"><style>'+style+'</style></head><body>'+body+'</body></html>').encode()
 (dst/"index.html").write_bytes(b)
 m=dict(id=key,title=title,kind="synthetic",status="ready",html_bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),resources=[])
 (dst/"manifest.json").write_text(json.dumps(m,indent=2))
 rows.append(m)
manifest.write_text(json.dumps(rows,indent=2))
