"""Add original sharing stress/edge cases without altering the M01 corpus."""
import hashlib,json,sys
from pathlib import Path
out=Path(sys.argv[1]); manifest=out/"results/manifest.json"; rows=json.loads(manifest.read_text())
fixtures={
    "styles-repeated": """<!doctype html><meta charset=utf-8><style>
    body{font:16px sans-serif}.item{color:#184868;font-size:14px}
    .item::before{content:"• ";color:#a62940}.item strong{color:#005500}
    </style>"""+"".join(f'<p class="item">Row {i} <strong>bold</strong></p>' for i in range(900)),
    "styles-edge": """<!doctype html><meta charset=utf-8><style>
    .same{font-size:18px;color:#334477}.same::before{content:"Prefix ";color:#a04030}
    .larger{font-size:24px}.red{--fg:#ff0000}.blue{--fg:#0000ff}
    section span{color:var(--fg)}.unbox{display:contents}
    .label::after{content:attr(data-label)}.pos{position:absolute;left:30px;top:20px}
    .holder{position:relative;height:80px}.same::first-letter{color:#0a7700}
    </style><p class=same>First</p><p class=same>Second</p><p class="same larger">Larger</p>
    <section class=red><span>Red</span></section><section class=blue><span>Blue</span></section>
    <div class=unbox>Visible contents</div><img class=unbox alt="Must not appear">
    <div class=label data-label="alpha"></div><div class=label data-label="beta"></div>
    <div class=holder><div class=pos>Outer<div class=pos>Inner</div></div></div>
    <textarea style="height:30px">A</textarea><textarea style="height:30px">B</textarea>"""
}
for key,html in fixtures.items():
    folder=out/"rootfs/corpus"/key;folder.mkdir(parents=True,exist_ok=True)
    data=html.encode();(folder/"index.html").write_bytes(data)
    rows.append(dict(id=key,status="ready",real=False,input_sha256=hashlib.sha256(data).hexdigest(),
        html_bytes=len(data),css_bytes=0,predecoded_asset_bytes=0))
manifest.write_text(json.dumps(rows,indent=2))
