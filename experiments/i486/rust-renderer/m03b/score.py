"""M03b — isolate author-only and author+cache early lifetime release."""
import json,re,sys
from pathlib import Path
out=Path(sys.argv[1]); res=out/"results"
plain=("weststar-vector","weststar-author","weststar-all")
variants=tuple(v for p in plain for v in (p,p+"-stage"))
phases=("start","input","html_parse","dom_ownership","setup","stylesheet_parse","cascade",
        "after_author","after_css","layout","release","surface","paint","output","cleanup")
def read(path,default):
    return json.loads(path.read_text()) if path.exists() else default
def parse(line):
    return {k:int(v) if re.fullmatch(r"-?\d+",v) and k!="crc32" else v
        for k,v in re.findall(r"(\w+)=([^\s]+)",line)}
def parse_guest(label):
    path=res/f"guest-{label}.log"
    raw=path.read_text(errors="replace") if path.exists() else ""
    boot={};cal={};runs={};current=None
    for line in raw.splitlines():
        if line.startswith("M01_BOOT "):boot=parse(line)
        elif line.startswith("M01_CALIBRATION "):cal=parse(line)
        elif line.startswith("M01_START "):
            _,case,v,*_=line.split()
            current=runs[case,v]=dict(case=case,variant=v,start=parse(line),rss=[],style=[],result={},oom=[])
        elif current is not None:
            if line.startswith("M02_RSS "):current["rss"].append(parse(line))
            elif line.startswith("M03_STYLE "):current["style"].append(parse(line))
            elif "Out of memory: Killed process" in line or "oom-kill:" in line:current["oom"].append(line)
            elif line.startswith("M01_RESULT "):current["result"]=parse(line);current=None
    return raw,boot,cal,runs
def valid(r):
    d=r.get("result",{})
    return d.get("protocol")==1 and d.get("rc")==0 and d.get("signal")==0 and d.get("timeout")==0 and d.get("bytes")==800*480*3 and d.get("ready_rss_kib",0)>0 and d.get("peak_rss_kib",0)>0
def match(a,b):
    return valid(a) and valid(b) and all(a["result"].get(k)==b["result"].get(k) for k in ("crc32","doc_height","css","bytes"))
def peak(r):
    d=r.get("result",{})
    return max(d.get("peak_rss_kib",-1),d.get("ready_rss_kib",-1),d.get("ready_vmhwm_kib",-1),*[x.get("rss_kib",-1) for x in r.get("rss",[])])
def mib(k):return f"{k/1024:.2f}" if k>=0 else "—"
def checkpoint(r,kind,phase):
    return next((x for x in r.get(kind,[]) if x.get("phase")==phase),{})
def rss_ok(r):
    return [x.get("phase") for x in r.get("rss",[])]==list(phases) and all(x.get("rss_kib",0)>0 and x.get("anon_kib",-1)>=0 for x in r["rss"])
def style_ok(r):
    ck=r.get("style",[])
    return [x.get("phase") for x in ck]==list(phases) and all(
        x["shells"]==x["links"] and 0<=x["vectors"]<=x["shells"] and x["shells"]<=x["peak_shells"] and x["vectors"]<=x["peak_vectors"] and
        x["shell_bytes"]>0 and x["vector_bytes"]>=x["props"]*4 for x in ck)
manifest=read(res/"manifest.json",[]);keys=[m["id"] for m in manifest if m["status"]=="ready"]
raw,boot,cal,runs=parse_guest("128")
regress=read(res/"regression.json",[])
checks=[]
lines=["# M03b — move one-shot stylesheet release before layout","",
       "Unmodified M03 control vs author-only release vs author+existing CSS caches/UA release. Actual swapless 128 MiB i486 Linux guest. Peak RSS from the plain executables; stage-only siblings instrumented separately.",
       "","| Case | M03 peak MiB | Authors early | All CSS early | Saved KiB (all) | CRC/geometry |",
       "|---|---:|---:|---:|---:|---|"]
for key in keys:
    a=runs.get((key,plain[0]),{})
    results={v:runs.get((key,v),{}) for v in variants}
    same={v:match(a,r) for v,r in results.items()}
    stages={v:rss_ok(r) and style_ok(r) for v,r in results.items() if v.endswith("-stage")}
    checks.append(dict(case=key,match=same,checkpoints=stages,peaks={v:peak(results[v]) for v in plain}))
    b,c=peak(results[plain[1]]),peak(results[plain[2]])
    lines.append(f"| {key} | {mib(peak(a))} | {mib(b)} | {mib(c)} | {peak(a)-c} | {all(same.values())} |")
lines+=["","### Wikipedia checkpoints (MiB RSS)","",
        "| Checkpoint | M03 | Authors early | All CSS early |","|---|---:|---:|---:|"]
for phase in phases:
    values=[mib(checkpoint(runs.get(("wikipedia-486",v+"-stage"),{}),"rss",phase).get("rss_kib",-1)) for v in plain]
    lines.append(f"| {phase} | {' | '.join(values)} |")
lines+=["","The control takes the same two extra checkpoints but frees nothing there. RSS can remain resident after free; these are residency readings, not exact requested allocation sizes.",
        "","### Cold 16 MiB guest trials","",
        "| Variant | Available before KiB | Completed | Matches roomy control | Peak MiB | Timeout | OOM log |",
        "|---|---:|---|---|---:|---|---|"]
low=[]
for v in plain+("weststar-all-stage",):
    rr,bb,_,rs=parse_guest("16-"+v)
    if not rr:continue
    r=rs.get(("wikipedia-486",v),{})
    d=r.get("result",{})
    good=match(runs.get(("wikipedia-486",plain[0]),{}),r)
    low.append(dict(variant=v,boot=bb,completed="M01_DONE" in rr,wiki=r,match=good,
                    blank=rs.get(("blank",v),{}),last_checkpoint=r.get("rss",[])[-1] if r.get("rss") else None))
    lines.append(f"| {v} | {r.get('start',{}).get('available_kib','?')} | {valid(r)} | {good} | {mib(peak(r))} | {d.get('timeout','?')} | {bool(r.get('oom'))} |")
for x in low:
    if x["last_checkpoint"]:lines.append(f"\n16 MiB instrumented last checkpoint: {x['last_checkpoint']}. Instrumentation is diagnostic, not equivalent to a plain-binary result.")
lines+=["","Each plain low-RAM trial boots independently and runs Wikipedia first. Watchdog timeout without an OOM kernel log is not proof of OOM. Successful low-RAM results apply to this bounded replay only.",""]
reg_ok=len(regress)==224 and len({(r.get("case"),r.get("scroll")) for r in regress})==224 and all(r.get("match") for r in regress)
for v in plain[1:]:
    n=sum(bool(r.get("candidates",{}).get(v,{}).get("match")) for r in regress)
    lines.append(f"{v}: {n}/{len(regress)} complete framebuffers byte-identical, including 12 below-fold viewport checks.")
probe=(res/"probe.log").read_text(errors="replace") if (res/"probe.log").exists() else ""
probe_ok="M03B_PROBE_OK" in probe
# A low-RAM failure is informative rather than a functional failure; do
# require all three cold-boot trials to produce a recorded Wikipedia outcome.
low_ok=all(any(x["variant"]==v and x["boot"].get("machine")=="i486" and x["boot"].get("swap_kib")==0 and
               x["wiki"].get("result") and x["completed"] for x in low) for v in plain)
ok=(len(keys)==len(manifest)==9 and len(runs)==len(keys)*len(variants)
    and all(all(c["match"].values()) and all(c["checkpoints"].values()) for c in checks)
    and boot.get("machine")=="i486" and boot.get("swap_kib")==0 and cal.get("ok")==1 and "M01_DONE" in raw and reg_ok and probe_ok and low_ok)
lines+=["",f"Lifetime probe: {probe_ok}; regression gate: {reg_ok}; low-RAM evidence complete: {low_ok}",
        f"Measurement/correctness acceptance: {ok}",""]
res.mkdir(parents=True,exist_ok=True)
(res/"summary.md").write_text("\n".join(lines))
(res/"results.json").write_text(json.dumps(dict(acceptance=ok,checks=checks,boot=boot,calibration=cal,low_ram=low,
    runs=list(runs.values()),regressions=[r for r in regress if not r.get("match")],manifest=manifest),indent=2))
print("\n".join(lines))
sys.exit(not ok)
