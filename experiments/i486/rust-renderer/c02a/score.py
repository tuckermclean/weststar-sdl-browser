#!/usr/bin/env python3
"""Normative independent fixtures; real replays are non-normative comparisons."""
import json,sys,csv,html,importlib.util
from pathlib import Path
from collections import Counter
spec=importlib.util.spec_from_file_location("c01_score",Path(__file__).resolve().parent.parent/"c01"/"score.py")
base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
capture,rows_from,pixels_changed,load_image,evaluate=(base.capture,base.rows_from,base.pixels_changed,base.load_image,base.evaluate)
TARGETS={"c02-flex-in-grid","c02-grid-in-flex","c02-grid-min-auto","c02-inline-inherited","c02-inline-zero-size","c02-inline-in-flex"}
def main(corpus,out):
    cases=json.loads((corpus/"cases.json").read_text())
    pages=json.loads((corpus/"manifest.json").read_text())
    rows=rows_from(out,"firefox-results.json");rows.update(rows_from(out,"native-results.json"))
    reports=[];real=[]
    for c in cases:
        k=c["id"];expected=load_image(corpus/"oracles"/(k+".png")) if c["kind"]=="geometry" else None
        def get(e):return evaluate(c,capture(out,rows,k+"--test",e),capture(out,rows,k+"--ref",e),expected)
        f=get("firefox")
        valid=f["status"]=="pass" and (c["kind"]!="geometry" or f["reference_oracle_changed_pixels"]==0)
        engines=["weststar","weststar-fixes"]+(["weststar-cache"] if c["suite"]=="cache" else [])
        reports.append(dict(case=k,suite=c["suite"],group=c["group"],title=c["title"],reference_valid=valid,firefox=f,
                            results={e:get(e) if valid else {"status":"excluded"} for e in engines}))
    for p in pages:
        if not p.get("real"):continue
        key=p["id"];f=capture(out,rows,key,"firefox")
        variants={}
        for e in ("weststar","weststar-fixes","weststar-cache"):
            n=capture(out,rows,key,e);r=rows.get((key,e),{})
            variants[e]=dict(status=r.get("status","missing"),changed_pixels=pixels_changed(f,n) if f and n else None,
                host_elapsed_s=r.get("host_elapsed_s"),sampled_qemu_hwm_kib=r.get("sampled_qemu_hwm_kib"),
                missing=r.get("asset_missing",[]),loaded=r.get("asset_loaded",[]),
                largest_file_surface_bytes=r.get("largest_file_surface_bytes"),raster_paint_reads=r.get("raster_paint_reads"))
        fixes=capture(out,rows,key,"weststar-fixes");cached=capture(out,rows,key,"weststar-cache")
        real.append(dict(case=key,snapshot_status=p["status"],firefox=bool(f),variants=variants,
                         cache_changed_pixels=pixels_changed(fixes,cached) if fixes and cached else None))
    scored=[r for r in reports if r["group"]!="harness"]
    status=lambda r,e:r["results"].get(e,{}).get("status","not-run")
    regressions=[r["case"] for r in scored if r["suite"]!="cache" and status(r,"weststar")=="pass" and status(r,"weststar-fixes")!="pass"]
    resolved=[r["case"] for r in reports if r["case"] in TARGETS and status(r,"weststar")=="fail" and status(r,"weststar-fixes")=="pass"]
    target_status={r["case"]:status(r,"weststar-fixes") for r in reports if r["case"] in TARGETS}
    controls=[r for r in reports if r["group"]=="harness"]
    controls_ok=all(r["reference_valid"] and all(v["status"]=="pass" for v in r["results"].values()) for r in controls)
    ready=[p for p in pages if p.get("status")=="ready"];complete=all((p["id"],e) in rows for p in ready for e in (("firefox","weststar","weststar-fixes","weststar-cache") if p.get("real") or p.get("asset_test") else ("firefox","weststar","weststar-fixes")))
    validation=all(r["reference_valid"] for r in reports if r["suite"] in ("c01","c02","cache")) and sum(r["reference_valid"] for r in reports if r["suite"]=="heldout")>=6
    # Prior C01/C02 exact baseline scores must reproduce; compare same corpus
    # and same host font install. If they don't, evidence is still archived.
    counts={}
    for suite in ("c01","c02","heldout","cache"):
        group=[r for r in scored if r["suite"]==suite and r["reference_valid"]]
        counts[suite]=dict(valid=len(group),total=sum(r["suite"]==suite for r in scored),
            baseline=sum(status(r,"weststar")=="pass" for r in group),
            fixes=sum(status(r,"weststar-fixes")=="pass" for r in group),
            cache=sum(status(r,"weststar-cache")=="pass" for r in group) if suite=="cache" else None)
    baseline_ok=counts["c01"]["baseline"]==62 and counts["c02"]["baseline"]==18
    cachecases={r["case"]:r for r in reports if r["suite"]=="cache"}
    cache_ok=status(cachecases["cache-pressure"],"weststar-fixes")=="fail" and status(cachecases["cache-pressure"],"weststar-cache")=="pass" and status(cachecases["cache-reuse"],"weststar-fixes")==status(cachecases["cache-reuse"],"weststar-cache")=="pass"
    pressure=rows.get(("cache-pressure--test","weststar-cache"),{})
    cache_ok=cache_ok and len(pressure.get("asset_loaded",[]))==5 and not pressure.get("asset_missing") and pressure.get("largest_file_surface_bytes",0)<=4*1024*1024 and pressure.get("raster_paint_reads",0)>=5
    zen=next(r for r in real if r["case"]=="zen-213")
    real_ok=zen["firefox"] and all(r["status"]=="rendered" for r in zen["variants"].values())
    harness=complete and controls_ok and validation and baseline_ok and real_ok
    acceptance=harness and not regressions and len(resolved)==len(TARGETS) and cache_ok
    result=dict(fixtures=reports,real=real,counts=counts,regressions=regressions,resolved=resolved,target_status=target_status,
        harness=harness,acceptance=acceptance,cache_ok=cache_ok,baseline_ok=baseline_ok)
    (out/"results.json").write_text(json.dumps(result,indent=2))
    with (out/"results.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(["case","suite","reference_valid","baseline","fixes","cache"])
        for r in reports:w.writerow([r["case"],r["suite"],r["reference_valid"],*[status(r,e) for e in ("weststar","weststar-fixes","weststar-cache")]])
    lines=["# C02a targeted remediation","","| Suite | Valid / total | Unchanged T01 | Layout/text fixes | Fixes + cache |","|---|---:|---:|---:|---:|"]
    for k,v in counts.items():lines.append(f"| {k} | {v['valid']}/{v['total']} | {v['baseline']} | {v['fixes']} | {v['cache'] if v['cache'] is not None else '—'} |")
    lines+=["",f"Resolved targets: {len(resolved)}/{len(TARGETS)}: "+", ".join(resolved),
            f"Regressions: {regressions or 'none'}",f"Target status: {target_status}",
            f"Cache pressure + reuse control: {cache_ok}","",
            "| Real replay | Variant | Changed pixels vs Firefox (not a pass metric) | Missing assets | Sampled host QEMU HWM KiB | Worker seconds |",
            "|---|---|---:|---:|---:|---:|"]
    for r in real:
        for e,v in r["variants"].items():lines.append(f"| {r['case']} | {e} ({v['status']}) | {v['changed_pixels']} | {len(v['missing'])} | {v['sampled_qemu_hwm_kib']} | {v['host_elapsed_s']} |")
    lines+=["",f"Harness: {harness}; acceptance: {acceptance}; complete={complete}, controls={controls_ok}, validated={validation}, baseline_reproduced={baseline_ok}, real_Zen={real_ok}.",
            "Raster telemetry measures file-surface bytes, not all gfx buffers. QEMU sampled host RSS/time is not real 486 performance. Real replays may have missing SVG/fonts/oversized rasters."]
    summary="\n".join(lines)+"\n";(out/"summary.md").write_text(summary);print(summary)
    esc=html.escape
    parts=['<!doctype html><meta charset=utf-8><title>C02a before/after</title><style>body{font:16px system-ui;margin:20px;background:#fafafa;color:#222}section{border-top:1px solid #aaa;margin:24px 0}article{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}img{width:100%;border:1px solid #999}pre{white-space:pre-wrap}</style><h1>C02a before / after</h1><pre>',esc(summary),'</pre>']
    for p in pages:
        key=p["id"]
        if key.endswith("--ref"):continue
        if not p.get("real") and not p.get("asset_test") and p.get("case") not in TARGETS and p.get("case") not in regressions and p.get("suite")!="heldout":continue
        parts.append(f"<section><h2>{esc(key)}</h2><article>")
        for e in ("firefox","weststar","weststar-fixes","weststar-cache"):
            if (key,e) not in rows:continue
            rel=f"{key}/{e}.png"
            if capture(out,rows,key,e) is not None:parts.append(f'<div><h3>{e}</h3><a href="{esc(rel)}"><img loading="lazy" src="{esc(rel)}"></a></div>')
            else:parts.append(f"<div>{e}: unavailable</div>")
        parts.append("</article></section>")
    (out/"index.html").write_text("".join(parts))
    if not harness:raise SystemExit("C02a harness incomplete")
    if not acceptance:raise SystemExit("C02a remediation target or nonregression gate not met; evidence preserved")
if __name__=="__main__":main(Path(sys.argv[1]),Path(sys.argv[2]))
