#!/usr/bin/env python3
"""Score independent fixtures and report bounded trace differences; never score real pages as conformance."""
import sys, json, re, html, csv, math, importlib.util
from pathlib import Path
from collections import Counter
spec=importlib.util.spec_from_file_location("c01_score",Path(__file__).resolve().parent.parent/"c01"/"score.py")
base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
capture,rows_from,pixels_changed,load_image,evaluate=(base.capture,base.rows_from,base.pixels_changed,base.load_image,base.evaluate)
KEYWORDS=set("display position float font-style text-align white-space box-sizing overflow-x overflow-y flex-direction align-items justify-content visibility".split())
NUMERIC={"font-size","font-weight","z-index"}
def decode(s):return "" if s=="-" else bytes.fromhex(s).decode("utf-8",errors="replace")
def parse_trace(path):
    nodes=[]; end=None
    for line in path.read_text(errors="replace").splitlines():
        parts=line.split()
        if not parts or not parts[0].startswith("C02_"):continue
        if parts[0]=="C02_NODE":
            _,ident,tag,mode,*r=parts
            rect=list(map(float,r))
            if len(rect)!=4 or not all(math.isfinite(x) for x in rect):raise ValueError("invalid rect")
            nodes.append(dict(id=decode(ident),tag=decode(tag),mode=mode,rect=rect,style={}))
        elif parts[0]=="C02_STYLE":
            _,ident,p,v=parts
            if not nodes or nodes[-1]["id"]!=decode(ident):raise ValueError("orphan style")
            nodes[-1]["style"][p]=decode(v)
        elif parts[0]=="C02_END":
            if end is not None:raise ValueError("duplicate end marker")
            end=int(parts[1])
        else:raise ValueError("unknown trace record")
    if end!=len(nodes) or end>128:raise ValueError("missing/malformed end marker")
    return nodes
def unique(nodes):
    counts=Counter(x["id"] for x in nodes)
    return {x["id"]:x for x in nodes if counts[x["id"]]==1}
def normalized(p,v):
    v=v.lower().strip()
    if p in KEYWORDS and re.fullmatch(r"[a-z-]+(?: [a-z-]+)*",v):return v
    if p=="font-weight":
        if v in ("normal","bold"):return {"normal":400,"bold":700}[v]
        if re.fullmatch(r"\d+(?:\.\d+)?",v):return float(v)
    if p=="z-index":
        if v=="auto":return v
        if re.fullmatch(r"-?\d+",v):return int(v)
    if p=="font-size" and re.fullmatch(r"-?\d+(?:\.\d+)?(?:px)?",v):return round(float(v.removesuffix("px")),2) if v.endswith("px") or float(v)==0 else None
    # Do not treat CSSOM used width/height/track sizes, lengths in different
    # units, shorthands, unexpanded currentColor or missing defaults as proof.
    return None
def compare(native,ref):
    n,f=unique(native),unique(ref);matches=[];unmatched=sorted(n.keys()^f.keys())
    for key in sorted(n.keys()&f.keys()):
        a,b=n[key],f[key];sty=[]
        if a["tag"].lower()!=b["tag"].lower():continue
        for p,v in a["style"].items():
            av,bv=normalized(p,v),normalized(p,b["style"].get(p,""))
            if av is not None and bv is not None and av!=bv:sty.append(dict(property=p,weststar=v,firefox=b["style"][p]))
        # First internal layout box vs Firefox viewport union is directional
        # evidence only. Exclude inline fallback and fragmented DOM rects.
        direct=a["mode"]=="box" and b["mode"]=="box" and b.get("fragments")==1 and b["style"].get("display") not in ("inline","contents")
        delta=[round(x-y,4) for x,y in zip(a["rect"],b["rect"])] if direct else None
        matches.append(dict(id=key,tag=a["tag"],native=a,firefox=b,direct=direct,delta=delta,
            style_differences=sty,geometry_candidate=bool(delta and max(map(abs,delta))>1),
            presence_candidate=(a["mode"]=="none")!=(b["mode"]=="none")))
    return dict(native_count=len(native),firefox_count=len(ref),matched=len(matches),unmatched=unmatched,
        duplicates_native=sorted(k for k,v in Counter(x["id"] for x in native).items() if v>1),
        duplicates_firefox=sorted(k for k,v in Counter(x["id"] for x in ref).items() if v>1),nodes=matches)
def trace_page(out,rows,key):
    normal=capture(out,rows,key,"weststar"); tr=capture(out,rows,key,"weststar-trace")
    identity=(pixels_changed(normal,tr)==0 if normal is not None and tr is not None else None)
    try:
        nt=parse_trace(out/key/"weststar-trace.log")
        ft=json.loads((out/key/"firefox-trace.json").read_text())
        (out/key/"weststar-trace.json").write_text(json.dumps(nt,indent=2))
        report=compare(nt,ft);report.update(identity=identity,trace_status="valid" if identity is True else "unverified")
    except (OSError,ValueError,KeyError,IndexError) as exc:
        report=dict(identity=identity,trace_status="invalid",error=str(exc),nodes=[])
    return report
def main(corpus,out):
    cases=json.loads((corpus/"cases.json").read_text());pages=json.loads((corpus/"manifest.json").read_text())
    rows=rows_from(out,"firefox-results.json");rows.update(rows_from(out,"native-results.json"))
    reports=[];real=[];traces={}
    for page in pages:
        key=page["id"]
        if page.get("status")=="ready" and not key.endswith("--ref"):
            traces[key]=trace_page(out,rows,key)
    for case in cases:
        key=case["id"];expected=load_image(corpus/"oracles"/(key+".png")) if case["kind"]=="geometry" else None
        def get(e):return evaluate(case,capture(out,rows,key+"--test",e),capture(out,rows,key+"--ref",e),expected)
        f=get("firefox"); valid=f["status"]=="pass" and (case["kind"]!="geometry" or f["reference_oracle_changed_pixels"]==0)
        n=get("weststar") if valid else {"status":"excluded"}
        t=traces.get(key+"--test",{})
        nodes=t.get("nodes",[]) if t.get("trace_status")=="valid" else []
        geom=sum(x["geometry_candidate"] or x["presence_candidate"] for x in nodes)
        style=sum(bool(x["style_differences"]) for x in nodes)
        if n["status"]=="fail":
            candidates=(["style/cascade"] if style else [])+(["layout/box mapping"] if geom else [])
            category=", ".join(candidates) if candidates else "paint, typography, or untraced layout/style"
            if t.get("trace_status")!="valid":category="trace not verified"
        else:category=n["status"]
        reports.append(dict(case=key,group=case["group"],title=case["title"],reference_valid=valid,
          firefox=f,weststar=n,trace_identity=t.get("identity"),trace_status=t.get("trace_status"),candidate=category,
          geometry_candidates=geom,style_candidates=style))
    for p in pages:
        if not p.get("real"):continue
        key=p["id"];t=traces.get(key,{})
        f=capture(out,rows,key,"firefox");n=capture(out,rows,key,"weststar")
        real.append(dict(case=key,snapshot_status=p["status"],firefox=bool(f),weststar=bool(n),
            exact_changed_pixels=pixels_changed(f,n) if f and n else None,
            trace_status=t.get("trace_status"),identity=t.get("identity"),matched=t.get("matched",0)))
    (out/"results.json").write_text(json.dumps(dict(fixtures=reports,real=real,traces=traces),indent=2))
    with (out/"results.csv").open("w",newline="") as f:
        fields=["case","group","reference_valid","status","candidate","geometry_candidates","style_candidates","trace_status","trace_identity"]
        w=csv.DictWriter(f,fieldnames=fields,extrasaction="ignore");w.writeheader()
        for r in reports:w.writerow(dict(r,status=r["weststar"]["status"]))
    scored=[r for r in reports if r["group"]!="harness"];valid=[r for r in scored if r["reference_valid"]]
    lines=["# C02 compositional conformance / layout investigation","",
           f"Independent static fixtures: {len(valid)}/{len(scored)} validated in Firefox; {sum(r['weststar']['status']=='pass' for r in valid)}/{len(valid)} pass unchanged T01.",
           "Traces are candidates, not proof of root cause. Real-page captures are diagnostic only; font differences and replay limits affect them.","",
           "| Case | Result | Candidate evidence | Geometry nodes | Style nodes |","|---|---|---|---:|---:|"]
    for r in reports:lines.append(f"| {r['case']} | {r['weststar']['status']} | {r['candidate']} | {r['geometry_candidates']} | {r['style_candidates']} |")
    lines+=["","## Real document replays","", "| Page | Snapshot | Firefox | T01 | Matched IDs | Trace |","|---|---|---|---|---:|---|"]
    for r in real:lines.append(f"| {r['case']} | {r['snapshot_status']} | {r['firefox']} | {r['weststar']} | {r['matched']} | {r['trace_status']} |")
    ready=[p["id"] for p in pages if p.get("status")=="ready"];complete=all((k,e) in rows for k in ready for e in (("firefox","weststar") if k.endswith("--ref") else ("firefox","weststar","weststar-trace")))
    controls=[r for r in reports if r["group"]=="harness"]
    controls_ok=all(r["reference_valid"] and r["weststar"]["status"]=="pass" and r["trace_identity"] is True for r in controls)
    cal=traces.get("control-match--test",{})
    calibration_ok=any(x["id"]=="calibration" and x["direct"] and x["native"]["rect"]==[0,0,100,80] and x["firefox"]["rect"]==[0,0,100,80] for x in cal.get("nodes",[]))
    trace_bad=[k for k,t in traces.items() if t["trace_status"]!="valid" and capture(out,rows,k,"weststar") is not None]
    real_ok=any(r["case"].startswith("zen-") and r["firefox"] and r["weststar"] and r["trace_status"]=="valid" and r["matched"]>0 for r in real)
    lines += ["",f"Harness: complete={complete}, controls={controls_ok}, calibration={calibration_ok}, real Zen evidence={real_ok}, unverified trace where baseline rendered={trace_bad or 'none'}.",
              "JSON includes the raw style snapshots, per-ID geometry, deltas and comparison exclusions; see the gallery and individual logs."]
    summary="\n".join(lines)+"\n";(out/"summary.md").write_text(summary);print(summary)
    esc=html.escape
    gallery=['<!doctype html><meta charset=utf-8><title>C02 composition</title><style>body{font:16px system-ui;margin:20px;background:#fafafa;color:#222}section{border-top:1px solid #aaa;margin:24px 0}article{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}img{width:100%;border:1px solid #999}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style><h1>C02 composition / trace</h1><pre>',esc(summary),'</pre>']
    for p in pages:
        k=p["id"]
        if k.endswith("--ref"):continue
        t=traces.get(k,{})
        gallery.append(f"<section><h2>{esc(k)}</h2><article>")
        for e in ("firefox","weststar"):
            rel=f"{k}/{e}.png"
            if capture(out,rows,k,e) is not None:gallery.append(f'<div><h3>{e}</h3><a href="{esc(rel)}"><img loading="lazy" src="{esc(rel)}"></a></div>')
            else:gallery.append(f"<div>{e}: unavailable</div>")
        gallery.append("</article>")
        interesting=[dict(id=x["id"],delta=x["delta"],styles=x["style_differences"],presence=x["presence_candidate"]) for x in t.get("nodes",[]) if x["geometry_candidate"] or x["style_differences"] or x["presence_candidate"]]
        gallery.append("<details><summary>Candidate trace differences</summary><pre>"+esc(json.dumps(interesting,indent=2))+"</pre></details></section>")
    (out/"index.html").write_text("".join(gallery))
    if not (complete and controls_ok and calibration_ok and real_ok and not trace_bad and len(valid)>=.85*len(scored)):
        raise SystemExit("C02 harness acceptance failed; diagnostic artifacts preserved")
if __name__=="__main__":main(Path(sys.argv[1]),Path(sys.argv[2]))
