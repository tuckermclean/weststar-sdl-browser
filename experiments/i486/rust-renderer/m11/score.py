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
    prefixes={"M04_FRAME":"frames","M02_RSS":"rss","M03_STYLE":"styles","M05_CENSUS":"census","M05_BUCKET":"buckets","M05_SITE":"sites","M02_PEAK_ORIGIN":"peak_origins","M04B_WAIT":"wait","M10_ENTER":"enters","M10_SAMPLE":"samples","M11_HEADERS":"headers"}
    for line in raw.splitlines():
        tag,_,rest=line.partition(" ")
        if tag=="M01_BOOT":boot=fields(rest)
        elif tag=="M01_CALIBRATION":cal=fields(rest)
        elif tag=="M04_START":
            x=fields(rest);case=x.get("case");duplicates+=case in runs or cur is not None
            cur=dict(start=x,frames=[],rss=[],styles=[],census=[],buckets=[],sites=[],checkpoints=[],peak_origins=[],wait=[],peak={},result={},oom=[],enters=[],samples=[],headers=[])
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

CSS_POINTS=("stylesheet_parse","cascade","after_author","after_css")
ALL_SITE_POINTS=CSS_POINTS+("release","output")
def profile_check(r,compact):
    checks=r.get("checkpoints",[])
    headers=r.get("headers",[])
    if not checks or [h.get("phase") for h in headers]!=[x.get("phase") for x in checks]:
        return False
    for x,h in zip(checks,headers):
        if any(x.get(k)!=0 for k in ("errors","dropped","site_dropped","zero_reallocs")):return False
        if len(x["origins"])!=13 or len({y["origin"] for y in x["origins"]})!=13:return False
        if any(sum(y[k] for y in x["origins"])!=x[k] for k in ("live","usable","count")):return False
        if x["usable"]<x["live"]:return False
        if h.get("compact")!=compact or h.get("errors")!=0:return False
        all_,cl,at,ps=(h.get(k,-1) for k in ("compounds","classes","attrs","pseudos"))
        p,l,a,z=(h.get(k,-1) for k in ("ptr_size","lens_size","attr_size","pseudo_size"))
        if min(all_,cl,at,ps,p,l,a,z)<0 or max(cl,at,ps)>all_:return False
        if all_ and min(p,l,a,z)<=0:return False
        if h["eager"]!=all_*(p+l+a+z) or h["populated"]!=cl*(p+l)+at*a+ps*z:return False
        if h["singleton"]!=(p+l+a+z if compact else 0):return False
        if h["actual"]!=(h["populated"]+h["singleton"] if compact else h["eager"]):return False
        if h["actual"]>x["live"]:return False
    for phase in ALL_SITE_POINTS:
        targets=[x for x in checks if x["phase"]==phase]
        rows=[x for x in r["sites"] if x["phase"]==phase]
        if len(targets)!=1 or not rows or len({(x["origin"],x["pc"]) for x in rows})!=len(rows):return False
        if any(sum(x[k] for x in rows)!=targets[0][k] for k in ("live","usable","count")):return False
    return True

def point(r,phase,kind="checkpoints"):
    return next((x for x in r.get(kind,[]) if x.get("phase")==phase),{})
def header_shape(h):
    return [h.get(x) for x in ("compounds","classes","attrs","pseudos","ptr_size","lens_size","attr_size","pseudo_size")]
def replay_ok():
    raw=read("replay.json")
    try:
        rows=json.loads(raw)
        return (len(rows)==229 and len({(x["suite"],x["case"]) for x in rows})==229
                and sum(len(x["frames"]) for x in rows)==981
                and all(x["match"] and len(x["frames"])==len(x["requested"])
                        and all(f["match"] for f in x["frames"]) for x in rows))
    except (TypeError,ValueError,KeyError):return False
def site_report(r,mode):
    # Map recorded return PCs to their containing/nearest preceding text
    # symbol, not necessarily their full inlined call tree.
    syms=[]
    for ln in read(f"{mode}.symbols").splitlines():
        parts=ln.split(maxsplit=3)
        if len(parts)==4 and parts[2] in ("t","T","w","W"):
            try:syms.append((int(parts[0],16),parts[3]))
            except ValueError:pass
    syms.sort();addrs=[x[0] for x in syms]
    def sym(pc):
        idx=bisect.bisect_right(addrs,int(pc,16)-1)-1
        return syms[idx][1] if idx>=0 else "unknown"
    rows=[]
    for phase in CSS_POINTS:
        now=[x for x in r["sites"] if x["phase"]==phase]
        for x in sorted(now,key=lambda x:x["live"],reverse=True):
            rows.append(dict(x,symbol=sym(x["pc"])))
    return rows
def main():
    global res
    res=Path(sys.argv[1])/"results";res.mkdir(parents=True,exist_ok=True)
    gs={label:guest(label) for label,_,_,_ in TRIALS}
    base=gs["128m-control-1"]
    reference=gs["128m-control-mark-1"]
    checks={};lines=["# M11 — empty selector collection headers","",
        "Exact M09 vs M11: independent boots, matched corpus, no swap. Allocation profiler runs only at 128 MiB; plain and marker siblings are independent.","",
        "| Trial | Case | CRC parity / 9 | Outcome | Last entered phase | Peak MiB | Faults | ms | Valid |",
        "|---|---|---:|---|---|---:|---:|---:|---|"]
    for label,ram,variant,cases in TRIALS:
        g=gs[label];boot=goodboot(g,ram,cases);mode=MODES[variant]
        checks[label]=dict(boot=boot,cases={})
        for case in cases:
            r=g["runs"].get(case,{});a=base["runs"].get(case,{})
            expected=signature(reference["runs"].get(case,{}))
            passed=complete(r,variant,case) and match(a,r)==len(SCROLLS)
            failure=resource_failure(r,variant,case,a,ram)
            if mode.endswith("-profile"):diag=profile_check(r,int(mode=="candidate-profile"))
            else:diag=trace_ok(r,"mark" if mode.endswith("-mark") else "control",expected,passed)
            ok=boot and diag and (passed or failure)
            e=last(r,"enters");d=r.get("result",{});w=last(r,"wait")
            parity=match(a,r);outcome="pass" if passed else "timeout/OOM" if failure else "invalid"
            checks[label]["cases"][case]=dict(valid=ok,passed=passed,outcome=outcome,diag=diag,
                parity=parity,last_entry=e,wait=w,result=d)
            lines.append(f"| {label} | {case} | {parity}/9 | {outcome} | {e.get('phase','—')} | {mib(d.get('peak_rss_kib'))} | {w.get('major_faults','—')} | {d.get('elapsed_ms','—')} | {ok} |")
    profs=[gs[f"128m-{m}-profile-1"]["runs"] for m in ("control","candidate")]
    lines+=["","## Selector ownership and transient requested heap","",
            "| Case | Point | Compounds | Empty-header savings KiB | All live KiB old → new | Interval peak KiB old → new | Shape same |",
            "|---|---|---:|---:|---|---|---|"]
    shape=True;wiki={}
    for c in CASES:
        a,b=[p.get(c,{}) for p in profs]
        for ph in CSS_POINTS:
            ah,bh=[point(x,ph,"headers") for x in (a,b)]
            ac,bc=[point(x,ph) for x in (a,b)]
            same=bool(ah and bh and header_shape(ah)==header_shape(bh))
            shape &= same
            if not all((ah,bh,ac,bc)):
                lines.append(f"| {c} | {ph} | — | — | — | — | False |");continue
            saved=ah["actual"]-bh["actual"]
            reduction=ac["interval_peak"]-bc["interval_peak"]
            if c=="wikipedia-486":wiki[ph]=dict(header_saved=saved,peak_saved=reduction,end_saved=ac["live"]-bc["live"],old=ah,new=bh)
            lines.append(f"| {c} | {ph} | {ah['compounds']} | {saved/1024:.1f} | {ac['live']/1024:.1f} → {bc['live']/1024:.1f} | {ac['interval_peak']/1024:.1f} → {bc['interval_peak']/1024:.1f} | {same} |")
    measurable=wiki.get("cascade",{}).get("header_saved",0)>=96*1024 and wiki.get("cascade",{}).get("peak_saved",0)>=64*1024
    lines+=["",f"Wiki exploratory improvement threshold (96 KiB headers and 64 KiB cascade interval peak): **{measurable}**. This is a performance verdict, not a data-validity gate.",""]
    allsites={m:site_report(p.get("wikipedia-486",{}),m) for m,p in zip(("control","compact"),profs)}
    (res/"wiki-css-sites.json").write_text(json.dumps(allsites,indent=2))
    lines+=["## Largest live allocation sites at cascade return (Wikipedia)","",
            "| Variant | Origin | Symbol near caller PC | Live KiB | Count |","|---|---|---|---:|---:|"]
    for m,rows in allsites.items():
        for x in [x for x in rows if x["phase"]=="cascade"][:12]:
            lines.append(f"| {m} | {x['origin']} | {x['symbol']} | {x['live']/1024:.1f} | {x['count']} |")
    probes=all("M11_PROBE_OK" in read(f"probe-{m}.log").splitlines() for m in ("control","compact"))
    replay=replay_ok()
    ok=probes and replay and shape and all(t["boot"] and all(x["valid"] for x in t["cases"].values()) for t in checks.values())
    lines+=["",f"Ownership probes: {probes}; 981 exact replay frames: {replay}; same selector shape: {shape}.",
            f"Acceptance (experiment validity): **{ok}**.",
            "The performance threshold is exploratory; 10/11 MiB timeout/OOM is recorded rather than misclassified as compatibility failure. Full site snapshots are at checkpoints, not the exact peak instant; interval peaks are tracked separately. Profile RSS includes instrumentation and is not used for RAM claims."]
    (res/"summary.md").write_text("\n".join(lines)+"\n")
    (res/"results.json").write_text(json.dumps(dict(acceptance=ok,improvement_threshold=measurable,probes=probes,replay=replay,shape=shape,wiki=wiki,checks=checks,guests=gs),indent=2))
    print("\n".join(lines))
    return not ok
if __name__=="__main__":sys.exit(main())
