"""Report actual process residency independently from vector bookkeeping."""
import json,re,sys
from pathlib import Path
out=Path(sys.argv[1]);res=out/"results"
variants=("weststar-cache","weststar-stage","weststar-vector","weststar-vector-stage")
phases=("start","input","html_parse","dom_ownership","setup","stylesheet_parse","cascade","layout","release","surface","paint","output","cleanup")
def read(p,default):
    return json.loads(p.read_text()) if p.exists() else default
def parse(line):
    return {k:int(v) if re.fullmatch(r"-?\d+",v) and k!="crc32" else v
        for k,v in re.findall(r"(\w+)=([^\s]+)",line)}
def parse_guest(ram):
    path=res/f"guest-{ram}.log"
    raw=path.read_text(errors="replace") if path.exists() else ""
    boot={};cal={};runs={};current=None
    for line in raw.splitlines():
        if line.startswith("M01_BOOT "):boot=parse(line)
        elif line.startswith("M01_CALIBRATION "):cal=parse(line)
        elif line.startswith("M01_START "):
            _,case,v,*_=line.split()
            current=runs[case,v]=dict(case=case,variant=v,rss=[],style=[],result={})
        elif current is not None:
            if line.startswith("M02_RSS "):current["rss"].append(parse(line))
            elif line.startswith("M03_STYLE "):current["style"].append(parse(line))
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
raw,boot,cal,runs=parse_guest(128)
raw16,boot16,_,runs16=parse_guest(16)
regress=read(res/"regression.json",[])
checks=[]
lines=["# M03 — share CSS property vectors without sharing node identity","",
       "Stock C02a vs shared-vector plain binaries; separately checkpointed twins. Real 128 MiB swapless 486 guest. Resident high water uses the maximum of observed ready RSS, VmHWM and wait4; checkpoints also sample smaps.","",
       "| Case | Stock peak MiB | Shared peak MiB | Delta KiB (saved positive) | Guest CRC/geometry | Live style shells / vectors at cascade |","|---|---:|---:|---:|---|---:|"]
for key in keys:
    a,st,b,bs=[runs.get((key,v),{}) for v in variants]
    same=all(match(a,x) for x in (st,b,bs))
    ck=checkpoint(bs,"style","cascade")
    invariants=rss_ok(st) and rss_ok(bs) and style_ok(bs)
    checks.append(dict(case=key,match=same,checkpoints=invariants,stock_peak_kib=peak(a),vector_peak_kib=peak(b),cascade=ck))
    lines.append(f"| {key} | {mib(peak(a))} | {mib(peak(b))} | {peak(a)-peak(b)} | {same} | {ck.get('shells','?')} / {ck.get('vectors','?')} |")
lines+=["","Style vector storage is requested bytes (excluding allocator overhead, values, maps and pseudo metadata outside the shell). Vectors shared on existing cascade-cache hits are not a count of all semantically unique computed styles.","",
        "| Case | Live shells + pool | Unique allocated vectors | Share events | Vector detaches | Shell + vector bytes after cascade |",
        "|---|---:|---:|---:|---:|---:|"]
for ch in checks:
    x=ch["cascade"]
    if x:
        n=(x["shells"]+x["pooled"])*x["shell_bytes"]+x["vectors"]*x["vector_bytes"]
        lines.append(f"| {ch['case']} | {x['shells']} + {x['pooled']} | {x['vectors']} | {x['shares']} | {x['detaches']} | {n:,} |")
lines+=["","### Wikipedia stage-only RSS (MiB)","",
        "| Checkpoint | Stock | Shared vector |","|---|---:|---:|"]
for phase in phases:
    a=checkpoint(runs.get(("wikipedia-486","weststar-stage"),{}),"rss",phase)
    b=checkpoint(runs.get(("wikipedia-486","weststar-vector-stage"),{}),"rss",phase)
    lines.append(f"| {phase} | {mib(a.get('rss_kib',-1))} | {mib(b.get('rss_kib',-1))} |")
lines+=["","### Practical 16 MiB guest trial","",
        f"Boot: {boot16}; completed test loop: {'M01_DONE' in raw16}","",
        "| Case | Variant | Completed | Matches 128 MiB control | Peak MiB | Timeout |","|---|---|---|---|---:|---|"]
low=[]
for key in ("blank","wikipedia-486"):
    for v in ("weststar-cache","weststar-vector"):
        r=runs16.get((key,v),{});good=match(runs.get((key,"weststar-cache"),{}),r)
        low.append(dict(case=key,variant=v,valid=valid(r),match=good,result=r.get("result",{})))
        lines.append(f"| {key} | {v} | {valid(r)} | {good} | {mib(peak(r))} | {r.get('result',{}).get('timeout','?')} |")
lines+=["","A 16 MiB guest timeout is not proof of OOM. A successful trial proves this bounded replay, not arbitrary websites or the whole shipping browser.",""]
reg_ok=len(regress)>=204 and all(r.get("match") for r in regress)
lines.append(f"Full C02a regression test/reference pages: {sum(bool(r.get('match')) for r in regress)}/{len(regress)} byte-identical. This is a regression test against C02a, not a fresh Firefox conformance certification.")
stress=next((x["cascade"] for x in checks if x["case"]=="styles-repeated"),{})
sharing=bool(stress and stress["shares"]>0 and stress["vectors"]<stress["shells"])
probe=(res/"probe.log").read_text(errors="replace") if (res/"probe.log").exists() else ""
probe_ok="M03_PROBE_OK" in probe
ok=(len(keys)==len(manifest)==9 and len(runs)==len(keys)*len(variants)
    and all(x["match"] and x["checkpoints"] for x in checks)
    and boot.get("machine")=="i486" and boot.get("swap_kib")==0 and cal.get("ok")==1 and "M01_DONE" in raw
    and sharing and reg_ok and probe_ok)
lines+=["",f"Direct probe: {probe_ok}; sharing actually exercised: {sharing}; regression gate: {reg_ok}",
        f"Measurement/correctness acceptance: {ok}",""]
res.mkdir(parents=True,exist_ok=True)
(res/"summary.md").write_text("\n".join(lines))
(res/"results.json").write_text(json.dumps(dict(acceptance=ok,checks=checks,boot=boot,calibration=cal,boot16=boot16,
    low_ram=low,runs=list(runs.values()),runs16=list(runs16.values()),regressions=[r for r in regress if not r.get("match")],manifest=manifest),indent=2))
print("\n".join(lines))
sys.exit(not ok)
