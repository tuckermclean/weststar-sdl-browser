"""Exercise boundaries across all three band sizes, also at nonzero scroll."""
import hashlib,json,sys
from pathlib import Path
out=Path(sys.argv[1])
fixtures={
"band-position": """<!doctype html><meta charset=utf-8><style>
html{background:linear-gradient(170deg,#fee,#ccf);background-attachment:fixed}
body{margin:0;font:20px sans-serif}header{position:fixed;top:17px;left:14px;width:310px;height:75px;background:#549;color:white;z-index:8}
nav{position:sticky;top:95px;height:89px;background:#a8d}
section{height:360px;border:5px solid #475;padding:9px}
</style><header>Fixed position across strips</header><div style="height:130px"></div><nav>Sticky bar across strips</nav>"""
+ "".join(f"<section>Section {i}<p>Scrolling text and a fixed canvas background.</p></section>" for i in range(15)),
"band-effects": """<!doctype html><meta charset=utf-8><style>
body{margin:0;background:linear-gradient(25deg,#abc,#fba);height:2400px}
.box{position:absolute;left:40px;top:19px;width:280px;height:420px;
border-radius:36px;background:linear-gradient(138deg,#f33,#37b);opacity:.7;
box-shadow:7px 13px 11px #333;transform:rotate(3deg);overflow:hidden}
.child{position:absolute;left:15px;top:84px;width:310px;height:210px;background:#7c5;filter:blur(5px)}
.other{position:absolute;left:365px;top:25px;width:320px;height:405px;background:radial-gradient(circle,#fd0,#247);border-radius:19px;transform:rotate(-6deg)}
</style><div class=box><div class=child>Blur and clip</div></div><div class=other>Gradient and transform</div>
<div class=box style="top:530px">After scrolling<div class=child></div></div>
<div class=other style="top:1810px">Deep document</div>""",
"band-overlap": """<!doctype html><meta charset=utf-8><style>
body{margin:0;font:19px serif;background:#f7f4ed}.panel{position:relative;height:255px;width:690px;border:3px dashed #852;padding:9px}
.overlay{position:absolute;top:48px;left:390px;width:260px;height:180px;background:rgba(30,80,150,.5);font-size:26px;border-radius:15px}
p{margin:3px;line-height:27px}img{float:left;margin:9px}
</style>"""+"".join(f'<div class=panel><p>Paragraph {i}: a row of text crossing scanline boundaries. <b>Bold</b>, <i>italic</i>, and <u>underlined</u> text.</p><p>More text spanning several lines.</p><p>Several interlocking rectangles and text.</p><div class=overlay>Overlay {i}<p>More text</p></div></div>' for i in range(20))
}
for root,manifest in [(out/"rootfs/corpus",out/"results/manifest.json"),(out/"regression-corpus",out/"regression-corpus/manifest.json")]:
    rows=json.loads(manifest.read_text())
    for key,html in fixtures.items():
        assert all(r["id"]!=key for r in rows)
        d=root/key;d.mkdir(parents=True,exist_ok=True)
        data=html.encode();(d/"index.html").write_bytes(data)
        rows.append(dict(id=key,status="ready",real=False,input_sha256=hashlib.sha256(data).hexdigest(),
                         html_bytes=len(data),css_bytes=0,predecoded_asset_bytes=0))
    manifest.write_text(json.dumps(rows,indent=2))
