"""Separate measurement completeness from each strip configuration's fidelity."""
import json,re,sys,statistics
from pathlib import Path
out=Path(sys.argv[1]);res=out/"results"
plain=("weststar-all","weststar-band128","weststar-band64","weststar-band32")
candidates=plain[1:]
variants=tuple(v for p in plain for v in (p,p+"-stage"))
height=dict(zip(plain,(480,128,64,32)))
prefix=("start","input","html_parse","dom_ownership","setup","stylesheet_parse","cascade",
        "after_author","after_css","layout","release")
def read(path,default):
    return json.loads(path.read_text()) if path.exists() else default
def fields(line):
    return {k:int(v) if re.fullmatch(r"-?\d+",v) and k!="crc32" else v
            for k,v in re.findall(r"(\w+)=([^\s]+)",line)}
def parse_guest(label):
    path=res/f"guest-{label}.log"
    raw=path.read_text(errors="replace") if path.exists() else ""
    boot={};cal={};runs={};current=None
    for line in raw.splitlines():
        if line.startswith("M01_BOOT "):boot=fields(line)
        elif line.startswith("M01_CALIBRATION "):cal=fields(line)
        elif line.startswith("M01_START "):
            _,case,v,*_=line.split()
            current=runs[case,v]=dict(case=case,variant=v,start=fields(line),rss=[],style=[],bands=[],result={},oom=[])
        elif current is not None:
            if line.startswith("M02_RSS "):current["rss"].append(fields(line))
            elif line.startswith("M03_STYLE "):current["style"].append(fields(line))
            elif line.startswith("M03C_BAND "):current["bands"].append(fields(line))
            elif line.startswith("M03C_TIME "):current["timing"]=fields(line)
            elif "Out of memory: Killed process" in line or "oom-kill:" in line:current["oom"].append(line)
            elif line.startswith("M01_RESULT "):current["result"]=fields(line);current=None
    return raw,boot,cal,runs
def valid(r):
    d=r.get("result",{})
    return (d.get("protocol")==1 and d.get("rc")==0 and d.get("signal")==0 and d.get("timeout")==0
            and d.get("bytes")==800*480*3 and d.get("ready_rss_kib",0)>0 and d.get("peak_rss_kib",0)>0
            and r.get("timing",{}).get("elapsed_ms",-1)>=0)
def match(a,b):
    return valid(a) and valid(b) and all(a["result"].get(k)==b["result"].get(k) for k in ("crc32","doc_height","css","bytes"))
def peak(r):
    d=r.get("result",{})
    return max(d.get("peak_rss_kib",-1),d.get("ready_vmhwm_kib",-1),d.get("ready_rss_kib",-1),
               *[x.get("hwm_kib",-1) for x in r.get("rss",[])],*[x.get("rss_kib",-1) for x in r.get("rss",[])])
def mib(k):return f"{k/1024:.2f}" if k>=0 else "—"
def timing(r):return r.get("timing",{}).get("elapsed_ms",-1)
def sec(r):return f"{timing(r)/1000:.2f}" if timing(r)>=0 else "—"
def expected_bands(v):
    n=height[v]
    return [dict(top=y,rows=min(n,480-y),bytes=800*min(n,480-y)*4) for y in range(0,480,n)] if v!="weststar-all" else []
def stage_ok(r,v):
    expected=expected_bands(v)
    phases=prefix+(("surface","paint","band_release")*len(expected) if expected else ("surface","paint"))+("output","cleanup")
    ck=r.get("style",[]);rss=r.get("rss",[])
    return (r.get("bands")==expected and [x.get("phase") for x in rss]==list(phases)
            and all(x.get("rss_kib",0)>0 and x.get("anon_kib",-1)>=0 for x in rss)
            and [x.get("phase") for x in ck]==list(phases)
            and all(x["shells"]==x["links"] and 0<=x["vectors"]<=x["shells"] and
                    x["shells"]<=x["peak_shells"] and x["vectors"]<=x["peak_vectors"] and
                    x["shell_bytes"]>0 and x["vector_bytes"]>=x["props"]*4 for x in ck))
manifest=read(res/"manifest.json",[]);keys=[m["id"] for m in manifest if m["status"]=="ready"]
raw,boot,cal,runs=parse_guest("128")
regress=read(res/"regression.json",[])
checks=[]
lines=["# M03c — scanline strip painting","",
       "Identical M03b layout and early release, alternate primary surface heights. Actual swapless 128 and 16 MiB i486 Linux guests. Peak RSS is the maximum observed for each worker; READY RSS alone is not comparable since strip workers announce READY after the first band.","",
       "| Case | Full peak MiB | 128 rows | 64 rows | 32 rows |","|---|---:|---:|---:|---:|"]
for key in keys:
    a=runs.get((key,plain[0]),{})
    rr={v:runs.get((key,v),{}) for v in variants}
    checks.append(dict(case=key,match={v:match(a,rr[v]) for v in variants},
                       instrumented_match={v:match(rr[v],rr[v+"-stage"]) for v in plain},
                       complete={v:valid(rr[v]) for v in variants},
                       checkpoints={v:stage_ok(rr[v+"-stage"],v) for v in plain},
                       peaks={v:peak(rr[v]) for v in plain}))
    lines.append(f"| {key} | "+" | ".join(mib(peak(rr[v])) for v in plain)+" |")
lines+=["","### Wikipedia in roomy guest","",
        "| Variant | Primary surface KiB | Peak MiB | Saved KiB | Wall seconds | CRC vs full |",
        "|---|---:|---:|---:|---:|---|"]
full=runs.get(("wikipedia-486",plain[0]),{})
for v in plain:
    r=runs.get(("wikipedia-486",v),{})
    lines.append(f"| {v} | {800*height[v]*4/1024:.1f} | {mib(peak(r))} | {peak(full)-peak(r)} | {sec(r)} | {match(full,r)} |")
lines+=["","### Cold 16 MiB guest — Wikipedia first","",
        "| Variant | Available before KiB | Completed | CRC vs roomy full | Peak MiB | Wall seconds | Timeout | OOM |",
        "|---|---:|---|---|---:|---:|---|---|"]
low=[]
for v in plain+("weststar-band64-stage",):
    rr,bb,_,rs=parse_guest("16-"+v)
    r=rs.get(("wikipedia-486",v),{});d=r.get("result",{})
    good=match(full,r)
    if rr:
        low.append(dict(variant=v,boot=bb,completed="M01_DONE" in rr,wiki=r,match=good,
                        blank=rs.get(("blank",v),{}),last_checkpoint=r.get("rss",[])[-1] if r.get("rss") else None))
    lines.append(f"| {v} | {r.get('start',{}).get('available_kib','?')} | {valid(r)} | {good} | {mib(peak(r))} | {sec(r)} | {d.get('timeout','?')} | {bool(r.get('oom'))} |")
lines+=["","The instrumented 64-row trial is diagnostic, not a plain-binary outcome. The last logged checkpoint and all attempted band sizes are available in results.json. Time is guest monotonic elapsed time under QEMU, including pipe transfer; not a physical 486 benchmark.","",
        "### Full byte-for-byte regression (215 documents + 21 scrolled viewports)","",
        "| Variant | Exact | Changed pixels (sum) | Replay time ratio (median) | Guest CRC exact | Qualified fidelity |",
        "|---|---:|---:|---:|---|---|"]
qualified={};per_variant={}
reg_complete=(len(regress)==236 and len({(r.get("case"),r.get("scroll")) for r in regress})==236
              and all("error" not in r and all("error" not in r.get("candidates",{}).get(v,{"error":"missing"})
                                               for v in candidates) for r in regress))
for v in candidates:
    rows=[r.get("candidates",{}).get(v,{}) for r in regress]
    n=sum(bool(r.get("match")) for r in rows);changed=sum(r.get("changed_pixels",0) for r in rows)
    ratios=[row["seconds"]/r["baseline_seconds"] for r,row in zip(regress,rows)
            if r.get("baseline_seconds",0)>0 and "seconds" in row]
    guest_exact=bool(keys) and all(c["match"][v] and c["match"][v+"-stage"] for c in checks)
    qualified[v]=reg_complete and n==236 and guest_exact and all(c["checkpoints"][v] and c["instrumented_match"][v] for c in checks)
    ratio=statistics.median(ratios) if ratios else None
    per_variant[v]=dict(exact=n,changed_pixels=changed,median_time_ratio=ratio,guest_exact=guest_exact,
                        qualified_fidelity=qualified[v],cold_16_exact=any(x["variant"]==v and x["match"] for x in low))
    lines.append(f"| {v} | {n}/{len(regress)} | {changed} | "+(f"{ratio:.2f}x" if ratio is not None else "—")+f" | {guest_exact} | {qualified[v]} |")
probe=(res/"probe.log").read_text(errors="replace") if (res/"probe.log").exists() else ""
# Require recorded cold outcomes even if the 16 MiB renderer cannot complete.
low_ok=all(any(x["variant"]==v and x["boot"].get("machine")=="i486" and x["boot"].get("swap_kib")==0 and
               x["wiki"].get("result") and x["completed"] for x in low) for v in plain+("weststar-band64-stage",))
roomy_ok=(len(keys)==len(manifest)==12 and len(runs)==len(keys)*len(variants) and
          all(all(c["complete"].values()) and all(c["checkpoints"].values()) and all(c["instrumented_match"].values()) for c in checks)
          and boot.get("machine")=="i486" and boot.get("swap_kib")==0 and cal.get("ok")==1 and "M01_DONE" in raw)
measured=roomy_ok and low_ok and reg_complete and "M03B_PROBE_OK" in probe
acceptance=measured and any(qualified.values())
lines+=["",f"Roomy guest complete: {roomy_ok}; cold evidence complete: {low_ok}; byte comparison complete: {reg_complete}.",
        f"Measurement complete: {measured}. At least one pixel-exact candidate: {any(qualified.values())}. Acceptance: {acceptance}.",
        "A candidate that passes fidelity but fails cold Wikipedia is not a 16 MiB success; a candidate that boots but changes pixels is not a faithful replacement.",""]
res.mkdir(parents=True,exist_ok=True)
(res/"summary.md").write_text("\n".join(lines))
(res/"results.json").write_text(json.dumps(dict(acceptance=acceptance,measurement_complete=measured,configurations=per_variant,
    checks=checks,boot=boot,calibration=cal,low_ram=low,runs=list(runs.values()),
    regressions=[r for r in regress if not r.get("match")],manifest=manifest),indent=2))
print("\n".join(lines))
sys.exit(not acceptance)
