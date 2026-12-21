"""Validate diagnostic traces against independent exact M09 frames."""
import bisect,json,re,sys
from collections import defaultdict
from pathlib import Path
from plan import CASES,VARIANTS,SCROLLS,TRIALS,COLD_CASES,MODES
res=None
def read(name):
    p=res/name
    return p.read_text(errors="replace") if p.exists() else ""
def fields(s):
    return {k:int(v) if re.fullmatch(r"-?\d+",v) and k not in ("crc32","pc") else v for k,v in re.findall(r"(\w+)=([^\s]+)",s)}
def guest(v):
    raw=read(f"guest-{v}.log")
    boot={};cal={};runs={};duplicates=0;cur=None
    prefixes={"M04_FRAME":"frames","M02_RSS":"rss","M03_STYLE":"styles","M05_CENSUS":"census","M05_BUCKET":"buckets","M05_SITE":"sites","M02_PEAK_ORIGIN":"peak_origins","M04B_WAIT":"wait","M10_ENTER":"enters","M10_SAMPLE":"samples"}
    for line in raw.splitlines():
        tag,_,rest=line.partition(" ")
        if tag=="M01_BOOT":boot=fields(rest)
        elif tag=="M01_CALIBRATION":cal=fields(rest)
        elif tag=="M04_START":
            x=fields(rest);case=x.get("case");duplicates+=case in runs or cur is not None
            cur=dict(start=x,frames=[],rss=[],styles=[],census=[],buckets=[],sites=[],checkpoints=[],peak_origins=[],wait=[],peak={},result={},oom=[],enters=[],samples=[])
            runs[case]=cur
        elif cur is not None:
            if tag in prefixes:cur[prefixes[tag]].append(fields(rest))
            elif tag=="M02_CHECK":cur["checkpoints"].append(dict(fields(rest),origins=[]))
            elif tag=="M02_ORIGIN" and cur["checkpoints"]:cur["checkpoints"][-1]["origins"].append(fields(rest))
            elif tag=="M02_PEAK":cur["peak"]=fields(rest)
            elif "Out of memory: Killed process" in line or "oom-kill:" in line:cur["oom"].append(line)
            elif tag=="M04_RESULT":cur["result"]=fields(rest);cur=None
    return dict(variant=v,boot=boot,calibration=cal,done="M01_DONE" in raw,runs=runs,duplicates=duplicates,
                panic="Kernel panic" in raw,host=json.loads(read(f"host-{v}.json") or "{}"))
def goodboot(g,ram=128,cases=CASES):
    return (g["done"] and not g["panic"] and g["host"].get("ram")==ram and g["host"].get("host_timeout")==False and g["boot"].get("machine")=="i486" and g["boot"].get("swap_kib")==0
            and (110 if ram==128 else ram-4)*1024<=g["boot"].get("memtotal_kib",0)<=ram*1024 and (ram!=128 or g["calibration"].get("ok")==1)
            and not g["duplicates"] and set(g["runs"])==set(cases))
def complete(r,v,c):
    d=r.get("result",{});f=r.get("frames",[])
    if not (d.get("protocol")==1 and d.get("rc")==d.get("signal")==d.get("timeout")==0
            and d.get("frames")==d.get("expected_frames")==len(SCROLLS)==len(f) and d.get("peak_rss_kib",0)>0
            and d.get("variant")==v and d.get("case")==c and r.get("start",{}).get("variant")==v and not r.get("oom")):return False
    return (len({x.get("doc_height") for x in f})==1 and len({x.get("css") for x in f})==1
            and d.get("css")==f[0].get("css") and
            all(x.get("frame")==i and x.get("requested")==req and x.get("pid")==d.get("pid") and x.get("pid",0)>1
                and x.get("bytes")==800*480*3 and x.get("elapsed_ms",-1)>=0 and x.get("idle_rss_kib",0)>0
                and x.get("idle_anon_kib",-1)>=0 and x.get("hwm_kib",0)>0
                and x.get("scroll")==min(req,x.get("doc_height",0)-480)
                and re.fullmatch(r"[0-9a-f]{8}",str(x.get("crc32","")))
                for i,(req,x) in enumerate(zip(SCROLLS,f))))
def match(a,b):
    return sum(all(x.get(k)==y.get(k) for k in ("frame","requested","scroll","doc_height","bytes","crc32","css")) for x,y in zip(a.get("frames",[]),b.get("frames",[])))

def signature(r):
    return [(x.get("phase"),x.get("frame"),x.get("band")) for x in r.get("enters",[])]

def complete_trace(r):
    sig=signature(r)
    phases=[x[0] for x in sig]
    startup=["start","input","html_parse","dom_ownership","setup","css_collect",
             "cascade","cascade_done","author_release","css_release","layout","layout_done","layout_release"]
    if not sig or sig[0]!=("start",-1,-1) or sig[-1]!=("done",-1,-1):return False
    # CSS fetch/parse may repeat; required startup milestones must all appear
    # once and in order. First frame gets detailed band markers, all frames idle.
    if [p for p in phases if p in startup]!=startup:return False
    paint=[x for x in sig if x[0] in ("surface","paint","pixels","band_release")]
    if paint!=[(p,0,band) for band in (0,128,256,384) for p in ("surface","paint","pixels","band_release")]:return False
    return [x for x in sig if x[0] in ("frame_start","idle")]==[(p,i,-1) for i in range(len(SCROLLS)) for p in ("frame_start","idle")]

def trace_ok(r,mode,expected=None,passed=False):
    enters,samples=r.get("enters",[]),r.get("samples",[])
    if mode=="control":return not enters and not samples
    pid=r.get("result",{}).get("pid")
    if not enters or not isinstance(pid,int) or pid<=1:return False
    if any(x.get("seq")!=i or x.get("pid")!=pid for i,x in enumerate(enters,1)):return False
    sig=signature(r)
    if sig[0]!=("start",-1,-1):return False
    if expected is not None and (sig!=expected[:len(sig)] or (passed and sig!=expected)):return False
    if passed and not complete_trace(r):return False
    if mode=="mark":return not samples
    # A killed process may emit the entry but die inside its sampler. Missing
    # earlier samples, extras, wrong PIDs, or invalid counters are not valid.
    if len(samples)!=len(enters) and (passed or len(samples)!=len(enters)-1):return False
    if not samples:return False
    for e,s in zip(enters,samples):
        if any(s.get(k)!=e.get(k) for k in ("seq","phase","frame","band","pid")):return False
        if any(not isinstance(s.get(k),int) or s[k]<0 for k in ("ms","rss_kib","anon_kib","available_kib","hwm_kib","minor_faults","major_faults","user_ms","sys_ms")):return False
    for a,b in zip(samples,samples[1:]):
        if any(b[k]<a[k] for k in ("ms","hwm_kib","minor_faults","major_faults","user_ms","sys_ms")):return False
    return True

def resource_failure(r,variant,case,baseline,ram):
    d=r.get("result",{})
    return (ram in (10,11) and case=="wikipedia-486" and d.get("variant")==variant and d.get("case")==case
            and r.get("start",{}).get("variant")==variant and d.get("expected_frames")==len(SCROLLS)
            and d.get("frames")==len(r.get("frames",[]))==match(baseline,r)
            and (d.get("timeout")==1 or bool(r.get("oom"))))

def mib(kib):
    return f"{kib/1024:.3f}" if isinstance(kib,int) and kib>=0 else "—"

def last(r,k):
    rows=r.get(k,[])
    return rows[-1] if rows else {}

def probe_ok(raw,mode):
    rows=[fields(l) for l in raw.splitlines() if l.startswith("M10_ENTER ")]
    samples=[fields(l) for l in raw.splitlines() if l.startswith("M10_SAMPLE ")]
    return ("M10_PROBE_OK" in raw.splitlines() and [x.get("phase") for x in rows]==["probe_first","probe_second"]
            and [x.get("seq") for x in rows]==[1,2] and
            ([x.get("seq") for x in samples]==[1,2] if mode=="sample" else not samples))

def main():
    global res
    res=Path(sys.argv[1])/"results";res.mkdir(parents=True,exist_ok=True)
    gs={label:guest(label) for label,_,_,_ in TRIALS}
    base=gs["128m-control-1"]
    reference=gs["128m-mark-1"]
    checks={};lines=["# M10 — locate the 10 MiB memory wall","",
                     "Exact M09 control vs two siblings linked from the same M09 objects. Marker-only emits phase entries; sample also reads process/system counters. No allocation profiler. All inputs are shared within this run.","",
                     "## Full guest parity and observer calibration (128 MiB)","",
                     "| Variant | Case | Frames matching / 9 | Total ms | Peak MiB | Entry count | Valid |",
                     "|---|---|---:|---:|---:|---:|---|"]
    coldlines=["","## Independent 12/11/10 MiB cold trials","",
               "| Trial | Case | Matching frames / 9 | Outcome | Last entered phase | Last sampled phase | Last anon KiB | Last available KiB | Major faults | Time ms | Valid |",
               "|---|---|---:|---|---|---|---:|---:|---:|---:|---|"]
    for label,ram,variant,cases in TRIALS:
        g=gs[label];boot=goodboot(g,ram,cases);mode=MODES[variant]
        checks[label]=dict(boot=boot,cases={})
        for case in cases:
            r=g["runs"].get(case,{});a=base["runs"].get(case,{})
            expected=signature(reference["runs"].get(case,{}))
            passed=complete(r,variant,case) and match(a,r)==len(SCROLLS)
            failure=resource_failure(r,variant,case,a,ram)
            diag=trace_ok(r,mode,expected if mode!="control" else None,passed)
            ok=boot and diag and (passed or failure)
            e,s=last(r,"enters"),last(r,"samples")
            d=r.get("result",{});w=last(r,"wait")
            parity=match(a,r)
            outcome="pass" if passed else "timeout/OOM" if failure else "invalid"
            checks[label]["cases"][case]=dict(valid=ok,passed=passed,outcome=outcome,trace_valid=diag,
                parity=parity,last_entry=e,last_sample=s,wait=w,result=d)
            if ram==128:
                lines.append(f"| {mode} | {case} | {parity}/9 | {d.get('elapsed_ms')} | {mib(d.get('peak_rss_kib'))} | {len(r.get('enters',[]))} | {ok} |")
            else:
                coldlines.append(f"| {label} | {case} | {parity}/9 | {outcome} | {e.get('phase','—')} | {s.get('phase','—')} | {s.get('anon_kib','—')} | {s.get('available_kib','—')} | {w.get('major_faults')} | {d.get('elapsed_ms')} | {ok} |")
    lines+=coldlines+["","## 10 MiB diagnosis",""]
    stalls=[]
    for label,ram,variant,cases in TRIALS:
        if ram!=10 or MODES[variant]=="control":continue
        c=checks[label]["cases"]["wikipedia-486"];e=c["last_entry"];s=c["last_sample"]
        if c["outcome"]=="timeout/OOM":
            # An unsampled final entry means observer may have stalled;
            # do not claim the renderer entered that operation.
            point=e.get("phase","missing")
            if MODES[variant]=="sample" and e.get("seq")!=s.get("seq"):point="inside_sampler_at_"+point
            stalls.append(point)
            lines.append(f"- {label}: last evidence **{point}**, {c['wait'].get('major_faults','missing')} major faults, {c['result'].get('elapsed_ms','missing')} ms.")
        else:lines.append(f"- {label}: {c['outcome']}.")
    if len(stalls)==4 and len(set(stalls))==1:
        diagnosis=f"All four traced 10 MiB timeouts reached the same last completed observer boundary: {stalls[0]}. That phase is the next optimization target, not an exact instruction address."
    elif stalls:diagnosis="The traced outcomes differ or have an incomplete sample. Retain each observation; do not assert one deterministic stall phase."
    else:diagnosis="No traced 10 MiB resource timeout was observed. Compare control and observer results before claiming a new RAM floor."
    lines+=["",diagnosis,"",
            "Phase entries precede the named operation; a sample is taken before that operation, not after its allocations. /proc/status RSS is approximate, not smaps_rollup. getrusage counts and kernel MemAvailable are separately recorded. Observer overhead is assessed by the marker-only sibling and unchanged control."]
    probes=all(probe_ok(read(f"probe-{m}.log"),m) for m in ("mark","sample"))
    ok=probes and all(t["boot"] and all(x["valid"] for x in t["cases"].values()) for t in checks.values())
    lines+=["",f"Observer probes: {probes}.",f"Acceptance: **{ok}**.",
            "Acceptance requires valid phase attribution and frame parity, not 10 or 11 MiB rendering success. No full allocation profiling or layout modifications were introduced."]
    (res/"summary.md").write_text("\n".join(lines)+"\n")
    (res/"results.json").write_text(json.dumps(dict(acceptance=ok,probes=probes,checks=checks,diagnosis=diagnosis,guests=gs),indent=2))
    print("\n".join(lines))
    return not ok

if __name__=="__main__":sys.exit(main())
