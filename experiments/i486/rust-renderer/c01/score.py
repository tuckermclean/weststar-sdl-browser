#!/usr/bin/env python3
"""Score paired screenshots, using Firefox only to validate the test oracle.

Never award credit merely because two broken or empty renderings agree.
"""
import argparse,csv,html,json
from collections import Counter
from pathlib import Path
from PIL import Image,ImageChops
ENGINES=("firefox","stele","weststar-old","weststar")
LABELS={"firefox":"Firefox","stele":"Stele","weststar-old":"Weststar R00b","weststar":"Weststar T01"}
W,H=800,480

def pixels_changed(a,b):
    diff=ImageChops.difference(a,b);r,g,bl=diff.split()
    return W*H-ImageChops.lighter(ImageChops.lighter(r,g),bl).histogram()[0]
def colored(im,rgb):
    return sum(n for n,c in im.getcolors(maxcolors=W*H) if c==rgb)
def evaluate(c,test,ref,expected=None):
    if test is None or ref is None:
        return {"status":"render-error","reason":"missing or failed test/reference capture"}
    changed=pixels_changed(test,ref)
    row={"pair_changed_pixels":changed}
    if c["kind"]=="geometry":
        assert expected is not None
        test_diff=pixels_changed(test,expected)
        ref_diff=pixels_changed(ref,expected)
        row.update(test_oracle_changed_pixels=test_diff,reference_oracle_changed_pixels=ref_diff)
        # An independent, explicit oracle can score the feature even when
        # this engine's simple positioned reference itself fails.
        row["status"]="pass" if test_diff==0 else "fail"
        return row
    if c["kind"]=="wpt":
        # The WPT cases have a solid green square or green text as an
        # independently meaningful reference characteristic.
        green=colored(ref,(0,128,0))
        row["reference_green_pixels"]=green
        if green<c["min_green"]:
            row.update(status="reference-error",reason="reference lacks required green pixels")
            return row
    else:
        test_ink=W*H-colored(test,(255,255,255))
        ref_ink=W*H-colored(ref,(255,255,255))
        row.update(test_ink=test_ink,reference_ink=ref_ink)
        if ref_ink<c["min_ink"]:
            row.update(status="reference-error",reason="reference blank or insufficient ink");return row
        if test_ink<c["min_ink"]:
            row.update(status="fail",reason="test blank or insufficient ink");return row
    row["status"]="pass" if (changed==0 if c["expectation"]=="match" else changed>=16) else "fail"
    return row

def load_image(p):
    try:
        with Image.open(p) as im:
            if im.size==(W,H):return im.convert("RGB")
    except (OSError,ValueError):pass
    return None
def rows_from(out,name):
    try:return {(r["case"],r["engine"]):r for r in json.loads((out/name).read_text())}
    except (OSError,ValueError):return {}
def capture(out,rows,key,engine):
    row=rows.get((key,engine))
    if not row or row.get("status")!="rendered":return None
    return load_image(out/key/(engine+".png"))

def main(corpus,out,reference_only=False):
    cases=json.loads((corpus/"cases.json").read_text())
    pages=json.loads((corpus/"manifest.json").read_text());rows=rows_from(out,"firefox-results.json")
    rows.update(rows_from(out,"native-results.json"))
    engines=("firefox",) if reference_only else ENGINES
    all_results=[];invalid=[]
    for c in cases:
        key=c["id"];expected=load_image(corpus/"oracles"/(key+".png")) if c["kind"]=="geometry" else None
        def get(e):return evaluate(c,capture(out,rows,key+"--test",e),capture(out,rows,key+"--ref",e),expected)
        ff=get("firefox")
        # Both Firefox geometry captures must agree with the independent RGB oracle.
        valid=ff["status"]=="pass" and (c["kind"]!="geometry" or ff["reference_oracle_changed_pixels"]==0)
        if not valid:invalid.append(key)
        result=dict(case=key,group=c["group"],title=c["title"],origin=c["origin"],kind=c["kind"],reference_valid=valid,engines={"firefox":ff})
        for e in engines[1:]:
            result["engines"][e]=get(e) if valid else {"status":"excluded","reason":"Firefox did not validate fixture"}
        all_results.append(result)
    (out/"results.json").write_text(json.dumps(all_results,indent=2)+"\n")
    with (out/"results.csv").open("w",newline="") as f:
        fields=["case","group","title","origin","kind","reference_valid","engine","status","pair_changed_pixels","test_oracle_changed_pixels","reference_oracle_changed_pixels","reason"]
        writer=csv.DictWriter(f,fieldnames=fields,extrasaction="ignore");writer.writeheader()
        for r in all_results:
            for e,s in r["engines"].items():writer.writerow(dict(r,engine=e,**s))
    scored=[r for r in all_results if r["group"]!="harness"]
    valid=[r for r in scored if r["reference_valid"]]
    lines=["# C01 static-web conformance baseline","",
        "No target JavaScript. Exact pixel geometry or same-engine reference pairs, validated against the host browser. This is a small diagnostic subset, not a WPT certification or comprehensive feature score.",
        f"Fixtures: {len(scored)} scored ({sum(r['origin']=='WPT' for r in scored)} unmodified pinned WPT); {len(valid)} validated; {len(scored)-len(valid)} excluded; 2 harness controls.","",
        "| Subsystem | Valid / total | "+" | ".join(LABELS[e] for e in engines)+" |",
        "|---|---|"+"---|"*len(engines)]
    for group in [*dict.fromkeys(r["group"] for r in scored),"TOTAL"]:
        allg=[r for r in scored if group=="TOTAL" or r["group"]==group];g=[r for r in allg if r["reference_valid"]]
        counts=[f"{sum(r['engines'][e]['status']=='pass' for r in g)}/{len(g)}" for e in engines]
        lines.append(f"| {group} | {len(g)}/{len(allg)} | "+" | ".join(counts)+" |")
    lines.extend(["","### Failure classification (validated fixtures only)","","| Engine | Pass | Pixel/behavior fail | Reference error | Render error |","|---|---:|---:|---:|---:|"])
    for e in engines:
        cnt=Counter(r["engines"][e]["status"] for r in valid)
        lines.append(f"| {LABELS[e]} | {cnt['pass']} | {cnt['fail']} | {cnt['reference-error']} | {cnt['render-error']} |")
    if invalid:lines.extend(["","Unvalidated fixtures (excluded for all engines): "+", ".join(invalid)])
    lines.extend(["","Look at results.csv for individual failures and exact changed-pixel counts. Host elapsed times are in native-results.json and firefox-results.json; not real hardware performance."])
    summary="\n".join(lines)+"\n";(out/"summary.md").write_text(summary);print(summary)
    esc=html.escape
    parts=['<!doctype html><meta charset=utf-8><title>C01 conformance gallery</title><style>body{font:16px system-ui;margin:20px;background:#fafafa;color:#222}section{border-top:1px solid #bbb;margin:24px 0}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.cell{min-width:0}img{width:100%;border:1px solid #bbb;background:white}h3{margin:5px 0}.pass{color:green}.fail{color:#b22}pre{white-space:pre-wrap}</style><h1>C01 conformance gallery</h1><pre>',esc(summary),'</pre>']
    for r in all_results:
        key=r["case"]
        parts.append(f'<section><h2>{esc(r["group"])} / {esc(r["title"])} ({esc(key)})</h2>')
        if not r["reference_valid"]:parts.append("<p>Excluded: Firefox did not validate fixture.</p>")
        parts.append('<div class="grid">')
        for e in engines:
            s=r["engines"][e]
            for side in ("test","ref"):
                rel=f"{key}--{side}/{e}.png";exists=(out/rel).exists()
                parts.append(f'<div class="cell"><h3>{LABELS[e]} — {side} — <span class="{esc(s["status"])}">{esc(s["status"])}</span></h3>')
                if exists:parts.append(f'<a href="{esc(rel)}"><img loading="lazy" src="{esc(rel)}"></a>')
                else:parts.append("<p>Capture unavailable</p>")
                parts.append("</div>")
        parts.append("</div></section>")
    (out/"index.html").write_text("".join(parts))
    # Tests that fail aren't CI failures. Broken harness, missing inputs,
    # and unverified reference suites are CI failures.
    controls=[r for r in all_results if r["group"]=="harness"]
    complete=all((p["id"],e) in rows for p in pages for e in engines)
    controls_ok=all(r["reference_valid"] and all(r["engines"][e]["status"]=="pass" for e in engines) for r in controls)
    if not complete or not controls_ok or len(valid)<0.85*len(scored):
        raise SystemExit(f"C01 harness incomplete: captures={complete}, controls={controls_ok}, validated={len(valid)}/{len(scored)}")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("corpus",type=Path);p.add_argument("out",type=Path)
    p.add_argument("--reference-only",action="store_true",help="local reference validation only")
    a=p.parse_args();main(a.corpus,a.out,a.reference_only)
