"""Validate framebuffer equivalence and explain live heap vs actual guest RSS."""
import bisect,json,re,sys
from pathlib import Path
out=Path(sys.argv[1]);res=out/"results"
manifest_path=res/"manifest.json";log_path=res/"guest-128.log"
manifest=json.loads(manifest_path.read_text()) if manifest_path.exists() else []
raw=log_path.read_text(errors="replace") if log_path.exists() else ""
phases=("start","input","html_parse","dom_ownership","setup","stylesheet_parse","cascade","layout","release","surface","paint","output","cleanup")
variants=("weststar-cache","weststar-stage","weststar-profile")
def parse(line):
    fields={}
    for k,v in re.findall(r'(\w+)=([^\s]+)',line):
        fields[k]=int(v) if re.fullmatch(r'-?\d+',v) and k not in ("crc32","pc") else v
    return fields
boot={};cal={};runs={};current=None
for line in raw.splitlines():
    if line.startswith("M01_BOOT "):boot=parse(line)
    elif line.startswith("M01_CALIBRATION "):cal=parse(line)
    elif line.startswith("M01_START "):
        _,case,variant,*_=line.split()
        current=runs[case,variant]={"case":case,"variant":variant,"checkpoints":[],"origins":[],"sites":[],"rss":[],"peak_origins":[],"peak":{},"result":{}}
    elif current is not None:
        for prefix,k in (("M02_CHECK ","checkpoints"),("M02_ORIGIN ","origins"),("M02_SITE ","sites"),("M02_RSS ","rss"),("M02_PEAK_ORIGIN ","peak_origins")):
            if line.startswith(prefix):current[k].append(parse(line));break
        else:
            if line.startswith("M02_PEAK "):current["peak"]=parse(line)
            elif line.startswith("M01_RESULT "):
                current["result"]=parse(line);current=None
symbols=[];symfile=res/"weststar-profile.symbols"
if symfile.exists():
    for line in symfile.read_text().splitlines():
        parts=line.split(None,3)
        if len(parts)==4 and parts[2] in ("T","t","W","w"):
            try:
                start,size=int(parts[0],16),int(parts[1],16)
                if size:symbols.append((start,start+size,parts[3]))
            except ValueError:pass
symbols.sort();starts=[s[0] for s in symbols]
def symbol(pc):
    address=int(str(pc),16)-1;i=bisect.bisect_right(starts,address)-1
    if i>=0 and symbols[i][0]<=address<symbols[i][1]:return symbols[i][2]
    return f"unresolved@{pc}"
def valid(r):
    d=r.get("result",{})
    return d.get("protocol")==1 and d.get("rc")==0 and d.get("signal")==0 and d.get("timeout")==0 and d.get("bytes")==800*480*3 and d.get("ready_rss_kib",0)>0 and d.get("peak_rss_kib",0)>0
def equivalent(a,b):
    return valid(a) and valid(b) and all(a["result"].get(k)==b["result"].get(k) for k in ("crc32","doc_height","css","bytes"))
def profile_valid(p):
    ck=p["checkpoints"]
    if [c.get("phase") for c in ck]!=list(phases):return False
    if not all(c.get("errors")==c.get("dropped")==c.get("site_dropped")==c.get("zero_reallocs")==0 and c.get("usable",-1)>=c.get("live",0) and c.get("rss_kib",0)>0 for c in ck):return False
    for c in ck:
        own=[x for x in p["origins"] if x.get("checkpoint")==c["phase"]]
        if len(own)!=13 or sum(x["live"] for x in own)!=c["live"] or sum(x["count"] for x in own)!=c["count"]:return False
    high=p["peak"]
    return bool(high and len(p["peak_origins"])==13 and high["live"]==ck[-1]["global_peak"] and high["live"]==sum(x["live"] for x in p["peak_origins"]) and high["live"]>0 and any(x["live"]>0 for x in p["sites"]))
def mib(bytes):return f"{bytes/1048576:.2f}"
def kib(x):return f"{x/1024:.2f}"
cases=[m["id"] for m in manifest if m["status"]=="ready"]
checks=[]
for c in cases:
    a,b,p=[runs.get((c,v),{}) for v in variants]
    matches=equivalent(a,b) and equivalent(a,p)
    stage_ok=[x.get("phase") for x in b.get("rss",[])]==list(phases) and all(x.get("rss_kib",-1)>0 and x.get("anon_kib",-1)>=0 for x in b.get("rss",[]))
    prof_ok=bool(p and profile_valid(p))
    for x in p.get("sites",[]):x["symbol"]=symbol(x["pc"])
    checks.append(dict(case=c,pixel_match=matches,stage_ok=stage_ok,profile_ok=prof_ok))
outlines=["# M02 — Live memory attribution (diagnostic, not optimization)","",
          "128 MiB real emulated 486, Linux 6.12, swap disabled. Stock C02a control vs checkpoint-only stage build vs allocator-instrumented profile. Same inputs and 800×480 framebuffer; all values MiB.",
          "Live requested bytes are not RSS. Allocation ownership is the phase of the original intercepted allocation (preserved across realloc); sites are exact binary return addresses resolved via symbols, not object types. Realloc internals, allocator metadata/retained pages, stack, static data, hidden libc calls, direct mmap and suballocations inside Lexbor arenas are not fully attributed. Profiling tables themselves are excluded from live-byte counts, but included in diagnostic RSS; use checkpoint-only RSS/control RSS as the residency reference.",
          "", "| Case | Control observed peak RSS | Control ready anon RSS | Profile live peak | Peak processing phase | Pixels / checkpoints / live accounting |","|---|---:|---:|---:|---|---|"]
for ch in checks:
    c=ch["case"];base=runs.get((c,variants[0]),{}).get("result",{});prof=runs.get((c,variants[2]),{}).get("peak",{})
    peak=max(base.get("peak_rss_kib",0),base.get("ready_rss_kib",0),base.get("ready_vmhwm_kib",0))
    outlines.append(f"| {c} | {kib(peak)} | {kib(base.get('ready_anon_kib',0))} | {mib(prof.get('live',0))} | {prof.get('phase','—')} | {ch['pixel_match']} / {ch['stage_ok']} / {ch['profile_ok']} |")
for c in cases:
    b=runs.get((c,variants[1]),{});p=runs.get((c,variants[2]),{})
    outlines.extend(["",f"## {c}","", "| Checkpoint | Stage-only RSS | Stage-only anonymous | Profile live requested | Profile live usable | Profile interval peak |","|---|---:|---:|---:|---:|---:|"])
    rs={x["phase"]:x for x in b.get("rss",[])}
    for x in p.get("checkpoints",[]):
        v=rs.get(x["phase"],{})
        outlines.append(f"| {x['phase']} | {kib(v.get('rss_kib',0))} | {kib(v.get('anon_kib',0))} | {mib(x['live'])} | {mib(x['usable'])} | {mib(x['interval_peak'])} |")
    outlines.extend(["","Live allocation ownership at global requested-byte peak:","", "| Origin | Live MiB |","|---|---:|"])
    for x in sorted(p.get("peak_origins",[]),key=lambda x:x["live"],reverse=True):
        if x["live"]:outlines.append(f"| {x['origin']} | {mib(x['live'])} |")
    outlines.extend(["","Largest live allocation sites after layout and after painting:","","| Checkpoint | Origin | Symbol | Live MiB | Count |","|---|---|---|---:|---:|"])
    for x in p.get("sites",[]):
        if x["checkpoint"] in ("layout","paint"):
            s=x["symbol"].replace("|","/");outlines.append(f"| {x['checkpoint']} | {x['origin']} | {s} | {mib(x['live'])} | {x['count']} |")
    ck=p.get("checkpoints",[])
    if ck:
        x=ck[-1];outlines.append(f"\nUntracked frees: {x['unknown_frees']}; untracked reallocs: {x['unknown_reallocs']}; final tracked live bytes: {x['live']}. Remaining tracked bytes may be process-global caches, not necessarily leaks.")
ok=(len(cases)==len(manifest)==7 and all(ch["pixel_match"] and ch["stage_ok"] and ch["profile_ok"] for ch in checks)
    and len(runs)==len(cases)*len(variants) and boot.get("machine")=="i486" and boot.get("swap_kib")==0 and cal.get("ok")==1 and "M01_DONE" in raw and bool(symbols))
outlines.extend(["",f"Measurement acceptance: {ok}",""])
res.mkdir(parents=True,exist_ok=True)
(res/"summary.md").write_text("\n".join(outlines))
(res/"results.json").write_text(json.dumps(dict(acceptance=ok,boot=boot,calibration=cal,checks=checks,runs=list(runs.values()),manifest=manifest),indent=2))
print("\n".join(outlines))
sys.exit(not ok)
