"""Require exact persistent parity and repeatable cold scrolling; preserve all failures."""
import json,re,statistics,sys
from pathlib import Path
from plan import GUEST_CASES,STAGE_CASES,SCROLLS,LONG_CASES,SHORT_SCROLLS,MAX_REVISIT_ANON_GROWTH_KIB
res=Path(sys.argv[1])/"results";res.mkdir(parents=True,exist_ok=True)
def load(path,default):
    return json.loads(path.read_text()) if path.exists() else default
def fields(s):
    return {k:int(v) if re.fullmatch(r"-?\d+",v) and k not in ("crc32",) else v for k,v in re.findall(r"(\w+)=([^\s]+)",s)}
def guest(label):
    p=res/f"guest-{label}.log";raw=p.read_text(errors="replace") if p.exists() else ""
    boot={};cal={};runs={};current=None
    for line in raw.splitlines():
        if line.startswith("M01_BOOT "):boot=fields(line)
        elif line.startswith("M01_CALIBRATION "):cal=fields(line)
        elif line.startswith("M04_START "):
            start=fields(line);current=dict(start=start,frames=[],rss=[],styles=[],bands=[],oom=[],result={})
            runs[(start["case"],start["variant"])]=current
        elif current is not None:
            if line.startswith("M04_FRAME "):current["frames"].append(fields(line))
            elif line.startswith("M02_RSS "):current["rss"].append(fields(line))
            elif line.startswith("M03_STYLE "):current["styles"].append(fields(line))
            elif line.startswith("M03C_BAND "):current["bands"].append(fields(line))
            elif "Out of memory: Killed process" in line or "oom-kill:" in line:current["oom"].append(line)
            elif line.startswith("M04_RESULT "):current["result"]=fields(line);current=None
    return dict(label=label,boot=boot,calibration=cal,done="M01_DONE" in raw,runs=runs)
def goodboot(g):
    return g["done"] and g["boot"].get("machine")=="i486" and g["boot"].get("swap_kib")==0
def complete(r):
    d=r.get("result",{});f=r.get("frames",[])
    if not (d.get("protocol")==1 and d.get("rc")==0 and d.get("signal")==0 and d.get("timeout")==0
            and d.get("frames")==d.get("expected_frames")==len(SCROLLS)==len(f) and d.get("peak_rss_kib",0)>0):return False
    return (len({x.get("doc_height") for x in f})==1 and len({x.get("css") for x in f})==1 and
            all(x.get("frame")==i and x.get("requested")==req and x.get("pid")==d.get("pid") and x.get("pid",0)>1
                and x.get("bytes")==800*480*3 and x.get("elapsed_ms",-1)>=0 and x.get("idle_rss_kib",0)>0
                and x.get("idle_anon_kib",-1)>=0 and x.get("hwm_kib",0)>0
                and x.get("scroll")==min(req,x.get("doc_height",0)-480)
                for i,(req,x) in enumerate(zip(SCROLLS,f))))
def parity(r,oracle):
    expected=oracle.get("frames",[]);actual=r.get("frames",[])
    return (complete(r) and oracle.get("match") and len(expected)==len(actual)==len(SCROLLS)
            and all(all(a.get(k)==b.get(k) for k in ("frame","requested","scroll","doc_height","bytes","crc32","css"))
                        for a,b in zip(actual,expected)))
def stage_ok(r):
    prefix=("start","input","html_parse","dom_ownership","setup","stylesheet_parse","cascade",
            "after_author","after_css","layout","release")
    phases=prefix+(("surface","paint","band_release")*4+("idle",))*len(SCROLLS)+("output","cleanup")
    bands=[dict(top=y,rows=min(128,480-y),bytes=800*min(128,480-y)*4) for y in range(0,480,128)]*len(SCROLLS)
    rss=r.get("rss",[]);styles=r.get("styles",[])
    return (r.get("bands")==bands and [x.get("phase") for x in rss]==list(phases)
            and all(x.get("rss_kib",0)>0 and x.get("anon_kib",-1)>=0 for x in rss)
            and [x.get("phase") for x in styles]==list(phases)
            and all(x["shells"]==x["links"] and 0<=x["vectors"]<=x["shells"] and
                    x["shells"]<=x["peak_shells"] and x["vectors"]<=x["peak_vectors"] for x in styles))
def drift(r):
    # Post-deep-scroll revisits at indices 12, 14, 16; compare equal offsets
    # only, after the page already traversed all requested positions.
    f=r.get("frames",[])
    a=[x.get("idle_anon_kib",-1) for x in f if x.get("frame",-1)>=12 and x.get("requested")==0]
    return max(a)-a[0] if len(a)==3 and min(a)>=0 else None
def drift_ok(r):
    d=drift(r);return d is not None and d<=MAX_REVISIT_ANON_GROWTH_KIB
def mib(x):return f"{x/1024:.2f}" if x is not None and x>=0 else "—"
def secs(x):return f"{x/1000:.2f}" if x is not None and x>=0 else "—"
def peak(r):
    return max([r.get("result",{}).get("peak_rss_kib",-1),*[x.get("hwm_kib",-1) for x in r.get("frames",[])],
               *[x.get("idle_rss_kib",-1) for x in r.get("frames",[])]])
def times(r):
    f=r.get("frames",[]);return (f[0].get("elapsed_ms") if f else None,
            statistics.median(x["elapsed_ms"] for x in f[1:]) if len(f)>1 else None)
def anon(r,index):
    f=r.get("frames",[]);return f[index].get("idle_anon_kib") if len(f)>index else None
replay=load(res/"replay.json",[])
oracle={(r["suite"],r["case"]):r for r in replay}
expected_frames=12*len(SCROLLS)+len(LONG_CASES)*len(SCROLLS)+(215-len(LONG_CASES))*len(SHORT_SCROLLS)
frames=[f for r in replay for f in r.get("frames",[])]
host_ok=(len(replay)==len(oracle)==227 and len(frames)==expected_frames and
         all(r.get("match") and "error" not in r for r in replay))
lines=["# M04 — persistent 128-row document scrolling","",
       "No reparse, restyle or layout after the first frame. Same M03c strip painter. Exact persistence parity uses the unchanged one-shot 128-row renderer; the older full-height discrepancies remain separately reported.","",
       "## Host replay", "",
       f"Exact persistence sessions: {sum(bool(r.get('match')) for r in replay)}/{len(replay)} (expected 227).",
       f"Exact persistent frames vs one-shot band128: {sum(bool(f.get('match')) for f in frames)}/{len(frames)} (expected {expected_frames}).",
       f"Exact frames vs full-height reference: {sum(bool(f.get('full_match')) for f in frames)}/{len(frames)}.",
       f"Largest RGB-channel deviation vs full height: {max((f.get('full_max_delta',0) for f in frames),default=0)}/255.","",
       "## Actual 128 MiB swapless i486 guest","",
       "| Document | Frames | Exact vs host band128 | Peak MiB | Idle anon first/final MiB | Initial seconds | Scroll median seconds | Revisit drift KiB |",
       "|---|---:|---|---:|---:|---:|---:|---:|"]
roomy=guest("128");checks=[]
for key in GUEST_CASES:
    r=roomy["runs"].get((key,"weststar-session"),{});ref=oracle.get(("guest",key),{})
    exact=parity(r,ref);initial,scroll_median=times(r)
    checks.append(exact)
    lines.append(f"| {key} | {len(r.get('frames',[]))} | {exact} | {mib(peak(r))} | {mib(anon(r,0))}/{mib(anon(r,-1) if r.get('frames') else None)} | {secs(initial)} | {secs(scroll_median)} | {drift(r)} |")
stages={}
for key in STAGE_CASES:
    r=roomy["runs"].get((key,"weststar-session-stage"),{})
    stages[key]=bool(parity(r,oracle.get(("guest",key),{})) and stage_ok(r))
roomy_ok=(goodboot(roomy) and roomy["calibration"].get("ok")==1 and
          len(roomy["runs"])==len(GUEST_CASES)+len(STAGE_CASES) and all(checks) and all(stages.values()) and
          drift_ok(roomy["runs"].get(("wikipedia-486","weststar-session"),{})))
lines+=["",f"Instrumented sequence proves one parse/cascade/layout and {len(SCROLLS)} paints with four strip allocations each: {stages}.","",
        "## Cold 16 MiB Wikipedia scrolling","",
        "| Trial | Frames | Exact vs one-shot | Peak MiB | Idle anon first/final MiB | Initial seconds | Scroll median seconds | Revisit drift KiB | OOM |",
        "|---|---:|---|---:|---:|---:|---:|---:|---|"]
cold=[];cold_checks=[]
for label in ("16-a","16-b","16-stage"):
    g=guest(label);cold.append(g)
    v="weststar-session-stage" if label.endswith("stage") else "weststar-session"
    r=g["runs"].get(("wikipedia-486",v),{});exact=parity(r,oracle.get(("guest","wikipedia-486"),{}))
    initial,scroll_median=times(r)
    lines.append(f"| {label} | {len(r.get('frames',[]))}/{len(SCROLLS)} | {exact} | {mib(peak(r))} | {mib(anon(r,0))}/{mib(anon(r,-1) if r.get('frames') else None)} | {secs(initial)} | {secs(scroll_median)} | {drift(r)} | {bool(r.get('oom'))} |")
    if label!="16-stage":
        blank=g["runs"].get(("blank",v),{})
        result=goodboot(g) and len(g["runs"])==2 and exact and drift_ok(r) and parity(blank,oracle.get(("guest","blank"),{}))
        cold_checks.append(bool(result))
    else:
        lines.append(f"\nDiagnostic 16 MiB stage checkpoint validation: {stage_ok(r)}. Not used to substitute for either plain cold trial.")
lines+=["","The 16 MiB drift limit is 256 KiB of additional anonymous RSS at the same top offset after the full scroll sequence. This is a short repeatability check, not proof of bounded memory on arbitrary sites or indefinite scrolling.",
        "Frame time includes command transfer, paint, streaming RGB and the idle marker (first frame includes parse/layout). Guest monotonic time under QEMU is not a benchmark of physical hardware.","",
        "### Per-frame Wikipedia evidence (first cold plain trial)","",
        "| Frame | Requested | Actual scroll | CRC32 | Idle RSS KiB | Idle anon KiB | High-water KiB | Available idle KiB | Time s |",
        "|---:|---:|---:|---|---:|---:|---:|---:|---:|"]
r=cold[0]["runs"].get(("wikipedia-486","weststar-session"),{})
for f in r.get("frames",[]):
    lines.append(f"| {f['frame']} | {f['requested']} | {f['scroll']} | {f['crc32']} | {f['idle_rss_kib']} | {f['idle_anon_kib']} | {f['hwm_kib']} | {f['available_idle_kib']} | {secs(f['elapsed_ms'])} |")
probe=(res/"probe.log").read_text(errors="replace") if (res/"probe.log").exists() else ""
ok=host_ok and roomy_ok and all(cold_checks) and len(cold_checks)==2 and "M03B_PROBE_OK" in probe
lines+=["",f"Host exact persistence: {host_ok}; roomy guest/checkpoints: {roomy_ok}; cold plain trial gates: {cold_checks}.",
        f"Acceptance: {ok}.",""]
def serial(g):
    return dict(g,runs=list(g["runs"].values()))
(res/"summary.md").write_text("\n".join(lines))
(res/"results.json").write_text(json.dumps(dict(acceptance=ok,host_ok=host_ok,roomy_ok=roomy_ok,cold_checks=cold_checks,
    stage_checks=stages,roomy=serial(roomy),cold=[serial(g) for g in cold],replay_mismatches=[r for r in replay if not r.get("match")]),indent=2))
print("\n".join(lines))
sys.exit(not ok)
