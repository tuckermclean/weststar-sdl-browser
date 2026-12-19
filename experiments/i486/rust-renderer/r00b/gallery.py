#!/usr/bin/env python3
"""Render real comparison contact sheets and offline HTML index; never fake pixels."""
import html, json, sys, hashlib
from pathlib import Path
from PIL import Image, ImageDraw, ImageChops, ImageStat
root=Path(sys.argv[1]); out=Path(sys.argv[2]); out.mkdir(exist_ok=True,parents=True)
pages=json.loads((root/"manifest.json").read_text())
engines=("firefox","stele","weststar")
labels={"firefox":"Firefox reference","stele":"Stele native","weststar":"Weststar (host-decoded assets)"}
rows={}
for f in (out/"firefox-results.json",out/"native-results.json"):
    if f.exists():
        for r in json.loads(f.read_text()):rows[(r["case"],r["engine"])]=r
def esc(s):return html.escape(str(s),quote=True)
def status(m,e): return rows.get((m["id"],e),{}).get("status","not run")
def verified(m,e):
    p=out/m["id"]/(e+".png")
    return status(m,e)=="rendered" and p.is_file()
def cell(m,e,size=(800,480)):
    if verified(m,e):
        with Image.open(out/m["id"]/(e+".png")) as im:return im.convert("RGB").resize(size,Image.Resampling.LANCZOS)
    im=Image.new("RGB",size,"#e9ebef")
    ImageDraw.Draw(im).text((12,12),f"{labels[e]}: {status(m,e)}",fill="#30343b")
    return im
parts=["<!doctype html><meta charset=utf-8><title>R00b browser rendering gallery</title><style>body{font:16px system-ui;margin:24px;background:#f2f4f7;color:#1e293b}section{background:white;padding:16px;margin:20px 0;border:1px solid #ddd} .grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}img{width:100%;border:1px solid #ccc} code{overflow-wrap:anywhere} small{color:#575f6b} @media(max-width:850px){.grid{grid-template-columns:1fr}}</style><h1>R00b: real-page replay baseline</h1><p>800 × 480 viewport. Scripts disabled. Local original images and fonts for Firefox/Stele; Weststar uses a host-decoded bounded raster cache and fallback bitmap fonts. Imports flattened; missing assets and unsupported formats logged. No physical 486 performance claims. Rust rewrite not yet implemented. Failed cells are explicitly labelled; images are actual engine output.</p>"]
summary=["# R00b real-page rendering baseline","","Native engines ran under QEMU user-mode -cpu 486; Firefox is a modern host reference. Not full-guest memory or timing evidence.","","| Page | Snapshot | Firefox | Stele | Weststar |","|---|---|---|---|---|"]
thumb=Image.new("RGB",(1200, len(pages)*272),"#e9ebef")
draw=ImageDraw.Draw(thumb)
for i,m in enumerate(pages):
    key=m["id"]; title=m["title"]; ready=m["status"]=="ready"
    summary.append("| "+" | ".join([title.replace("|","/"),m["status"],*(status(m,e) for e in engines)])+" |")
    parts.append(f'<section><h2>{esc(title)}</h2><p>Source: <code>{esc(m.get("final_url",m.get("url","authored smoke")))}</code> &middot; snapshot {esc(m["status"])}</p>')
    if ready:
        parts.append(f'<p><small>HTML {m["html_bytes"]} bytes &middot; {m.get("linked_sheets",0)} linked sheets &middot; {m.get("trimmed_trailing_nodes",0)} trailing nodes removed &middot; SHA-256 <code>{esc(m["sha256"])}</code>. <a href="../manifests/{esc(key)}/manifest.json">Capture provenance</a>.</small></p>')
    else:parts.append('<p>'+esc("; ".join(m.get("errors",[])))+'</p>')
    assets=[x for x in m["resources"] if x.get("kind")=="asset"]
    parts.append(f'<p>Assets captured: {sum("file" in x for x in assets)}/{len(assets)}; raster-ready for Weststar: {sum("native_raster" in x for x in assets)}; CSS imports inlined: {m.get("imports_inlined",0)}.</p>')
    parts.append('<div class="grid">')
    sheet=Image.new("RGB",(2400,520),"#e9ebef");sd=ImageDraw.Draw(sheet)
    for j,e in enumerate(engines):
        row=rows.get((key,e),{})
        parts.append(f'<div><h3>{labels[e]} — {esc(status(m,e))}</h3>')
        if verified(m,e):parts.append(f'<a href="{esc(key)}/{e}.png"><img src="{esc(key)}/{e}.png" alt="{labels[e]}"></a>')
        else:parts.append(f'<p>{esc(row.get("error","Not rendered"))}</p>')
        if e!="firefox" and verified(m,e) and verified(m,"firefox"):
            with Image.open(out/key/(e+".png")) as a,Image.open(out/key/"firefox.png") as b:
                mae=sum(ImageStat.Stat(ImageChops.difference(a.convert("RGB"),b.convert("RGB"))).mean)/3
            parts.append(f'<small>Mean absolute RGB error vs Firefox: {mae:.2f}/255 (diagnostic only)</small>')
        if e=="weststar":
            parts.append(f'<small>Cache loaded {len(row.get("asset_loaded",[]))} unique rasters; missing {len(row.get("asset_missing",[]))}.</small>')
        elif e=="firefox":
            parts.append(f'<small>HTTP image/font responses: {sum(r.get("kind") in ("image","font") and r.get("status")==200 for r in row.get("responses",[]))}; failed requests: {len(row.get("failed_requests",[]))}.</small>')
        if key=="smoke":parts.append(f'<p>Image and background pixel samples: {esc(row.get("asset_pixels","unavailable"))}</p>')
        parts.append('</div>')
        sheet.paste(cell(m,e),(j*800,40))
        sd.text((j*800+12,12),labels[e]+" | "+status(m,e),fill="#1f2937")
        thumb.paste(cell(m,e,(400,240)),(j*400,i*272+32))
        draw.text((j*400+8,i*272+4),f"{title} | {labels[e]}",fill="#1e293b")
    parts.append('</div></section>')
    (out/key).mkdir(exist_ok=True)
    sheet.save(out/key/"comparison.png")
thumb.save(out/"gallery.png")
(out/"index.html").write_text("".join(parts))
(out/"summary.md").write_text("\n".join(summary)+"\n")
print("\n".join(summary))
# Real-page failures are evidence, not false conformance. Gate the harness on
# the independent smoke and actually captured real examples.
smoke=next(p for p in pages if p["id"]=="smoke")
wiki=any(p["kind"]=="wiki" and verified(p,"firefox") for p in pages)
zen=any(p["kind"]=="zen" and verified(p,"firefox") for p in pages)
if verified(smoke,"firefox"):
    with Image.open(out/"smoke/firefox.png") as im:
        smoke_ref=im.convert("RGB").getpixel((20,20))==(36,104,172) and im.convert("RGB").getpixel((20,100))==(224,128,32)
else:smoke_ref=False
asset_ref=all(rows.get(("smoke","firefox"),{}).get("asset_pixels",[False]))
asset_weststar=all(rows.get(("smoke","weststar"),{}).get("asset_pixels",[False]))
zen_assets=any(p["kind"]=="zen" and verified(p,"firefox") and any(r.get("kind")=="asset" and r.get("file") for r in p.get("resources",[])) for p in pages)
if not (smoke_ref and all(verified(smoke,e) for e in engines) and asset_ref and asset_weststar and wiki and zen and zen_assets):
    raise SystemExit("R00b incomplete: require geometry on all engines, asset-pixel oracle on Firefox/Weststar, Wikipedia and asset-inclusive Zen reference")
