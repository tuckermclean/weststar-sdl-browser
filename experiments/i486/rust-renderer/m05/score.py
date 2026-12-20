"""Gate audit validity before interpreting retention; retain raw rows and evidence."""
import bisect,json,re,sys
from collections import defaultdict
from pathlib import Path
from plan import CASES,VARIANTS,SCROLLS,PREFIX,TEARDOWN,PHASES
res=Path(sys.argv[1])/"results";res.mkdir(parents=True,exist_ok=True)
def read(name):
    p=res/name
    return p.read_text(errors="replace") if p.exists() else ""
def fields(s):
    return {k:int(v) if re.fullmatch(r"-?\d+",v) and k not in ("crc32","pc") else v for k,v in re.findall(r"(\w+)=([^\s]+)",s)}
def guest(v):
    raw=read(f"guest-{v}.log")
    boot={};cal={};runs={};duplicates=0;cur=None
    prefixes={"M04_FRAME":"frames","M02_RSS":"rss","M03_STYLE":"styles","M05_CENSUS":"census","M05_BUCKET":"buckets","M05_SITE":"sites","M02_PEAK_ORIGIN":"peak_origins","M04B_WAIT":"wait"}
    for line in raw.splitlines():
        tag,_,rest=line.partition(" ")
        if tag=="M01_BOOT":boot=fields(rest)
        elif tag=="M01_CALIBRATION":cal=fields(rest)
        elif tag=="M04_START":
            x=fields(rest);case=x.get("case");duplicates+=case in runs or cur is not None
            cur=dict(start=x,frames=[],rss=[],styles=[],census=[],buckets=[],sites=[],checkpoints=[],peak_origins=[],wait=[],peak={},result={},oom=[])
            runs[case]=cur
        elif cur is not None:
            if tag in prefixes:cur[prefixes[tag]].append(fields(rest))
            elif tag=="M02_CHECK":cur["checkpoints"].append(dict(fields(rest),origins=[]))
            elif tag=="M02_ORIGIN" and cur["checkpoints"]:cur["checkpoints"][-1]["origins"].append(fields(rest))
            elif tag=="M02_PEAK":cur["peak"]=fields(rest)
            elif "Out of memory: Killed process" in line or "oom-kill:" in line:cur["oom"].append(line)
            elif tag=="M04_RESULT":cur["result"]=fields(rest);cur=None
    return dict(variant=v,boot=boot,calibration=cal,done="M01_DONE" in raw,runs=runs,duplicates=duplicates)
def goodboot(g):
    return (g["done"] and g["boot"].get("machine")=="i486" and g["boot"].get("swap_kib")==0
            and 110*1024<=g["boot"].get("memtotal_kib",0)<=128*1024 and g["calibration"].get("ok")==1
            and not g["duplicates"] and set(g["runs"])==set(CASES))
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
def style_ok(r):
    s=r.get("styles",[])
    return ([x.get("phase") for x in s]==list(PHASES)
            and all(x["shells"]==x["links"] and 0<=x["vectors"]<=x["shells"]
                    and x["shells"]<=x["peak_shells"] and x["vectors"]<=x["peak_vectors"] for x in s))
def stage_ok(r):
    rs=r.get("rss",[])
    return ([x.get("phase") for x in rs]==list(PHASES) and all(x.get("rss_kib",0)>0 and x.get("anon_kib",-1)>=0 for x in rs) and style_ok(r))
def profile_ok(r):
    ck=r.get("checkpoints",[])
    if [x.get("phase") for x in ck]!=list(PHASES) or not style_ok(r):return False
    for x in ck:
        if not (x.get("errors")==x.get("dropped")==x.get("site_dropped")==x.get("zero_reallocs")==0
                and x.get("usable",-1)>=x.get("live",0)>=0 and x.get("rss_kib",0)>0):return False
        o=x["origins"]
        if len(o)!=13 or len({y["origin"] for y in o})!=13 or any(y["checkpoint"]!=x["phase"] for y in o):return False
        if any(sum(y[k] for y in o)!=x[k] for k in ("live","usable","count")):return False
    high=r.get("peak",{});o=r.get("peak_origins",[])
    if not (len(o)==13 and len({x["origin"] for x in o})==13 and high.get("live")==ck[-1]["global_peak"]==sum(x["live"] for x in o)>0):return False
    for phase in ("release","output"):
        target=next(x for x in ck if x["phase"]==phase)
        sites=[x for x in r["sites"] if x.get("phase")==phase]
        if not sites or any(sum(x[k] for x in sites)!=target[k] for k in ("live","usable")):return False
    return all(x.get("phase") in ("release","output") for x in r["sites"])
POINTS=("release","first_idle","last_idle")
def census_ok(r):
    ce=r.get("census",[]);b=r.get("buckets",[]);ck=r.get("checkpoints",[])
    if [x.get("point") for x in ce]!=list(POINTS) or len(b)!=63 or len(ck)!=len(PHASES):return False
    for x,idx in zip(ce,(len(PREFIX)-1,len(PREFIX),len(PREFIX)+len(SCROLLS)-1)):
        rows=[y for y in b if y.get("point")==x["point"]]
        if not (x.get("depth_limit")==0 and x.get("boxes",0)>0 and x.get("dom_nodes",0)>0
                and 0<=x.get("dom_direct",-1)<=x["dom_nodes"] and 0<=x.get("style_map_direct",-1)<=x.get("style_map_entries",-1)
                and len(rows)==len({y.get("kind") for y in rows})==21):return False
        if not all(y.get("usable",-1)>=y.get("requested",0)>=0 and y.get("tracked",-1)>=0 and y.get("untracked",-1)>=0 for y in rows):return False
        if any(sum(y[k] for y in rows)>ck[idx][key] for k,key in (("requested","live"),("usable","usable"))):return False
    return True
symbols=[]
for line in read("profile.symbols").splitlines():
    p=line.split(None,3)
    if len(p)==4 and p[2] in ("T","t","w","W"):
        try:
            start,size=int(p[0],16),int(p[1],16)
            if size:symbols.append((start,start+size,p[3]))
        except ValueError:pass
symbols.sort();starts=[s[0] for s in symbols]
def symbol(pc):
    a=int(str(pc),16)-1;i=bisect.bisect_right(starts,a)-1
    return symbols[i][2] if i>=0 and symbols[i][0]<=a<symbols[i][1] else f"unresolved@{pc}"
def mib(x):return f"{x/1048576:.3f}" if x is not None else "—"
def rss(x):return f"{x/1024:.3f}" if x is not None else "—"
def get(l,i,k):return l[i].get(k) if -len(l)<=i<len(l) else None
guests=[guest(v) for v in VARIANTS];checks={}
lines=["# M05 — retained document memory audit","","Three independent 128 MiB swapless i486 guest boots. Control is the unchanged M04b mapped-image session; diagnostic siblings retain the same rendering until QUIT. CRC32 parity is a frame-integrity check, not a bytewise comparison. This audit makes no new 16 MiB or speed claim.","",
       "Tracked allocations exclude census bookkeeping and do not measure allocator metadata, retained empty pages, stack, static data, mmap, opaque suballocations, or all libc internals. Stage-only and control RSS are the residency measurements. Teardown deltas are order-dependent; a directly referenced object is not necessarily essential, and lack of a direct reference is not proof of safety.","",
       "| Document | Exact diagnostic CRCs / 18 | Stage / profile / census valid | Control idle anon first / last MiB | Tracked live release / first idle / last idle MiB |","|---|---:|---|---:|---:|"]
for c in CASES:
    a,b,p=[g["runs"].get(c,{}) for g in guests]
    complete_ok=all(complete(r,v,c) for r,v in zip((a,b,p),VARIANTS))
    parity=match(a,b)+match(a,p)
    checks[c]=dict(complete=complete_ok,matching_frames=parity,stage=stage_ok(b),profile=profile_ok(p),census=census_ok(p))
    ch=checks[c];f=a.get("frames",[]);ck=p.get("checkpoints",[])
    lines.append(f"| {c} | {parity}/18 | {ch['stage']} / {ch['profile']} / {ch['census']} | {rss(get(f,0,'idle_anon_kib'))} / {rss(get(f,-1,'idle_anon_kib'))} | {mib(get(ck,len(PREFIX)-1,'live'))} / {mib(get(ck,len(PREFIX),'live'))} / {mib(get(ck,len(PREFIX)+len(SCROLLS)-1,'live'))} |")
    for x in p.get("sites",[]):x["symbol"]=symbol(x["pc"])
for c in CASES:
    p=guests[2]["runs"].get(c,{});b=guests[1]["runs"].get(c,{})
    ck=p.get("checkpoints",[]);rs=b.get("rss",[])
    if not ck:continue
    lines+=["",f"## {c}: ordered teardown after QUIT","","| Checkpoint | Tracked requested MiB | Released since preceding mark MiB | Tracked usable MiB | Live blocks | Stage anon / RSS MiB |","|---|---:|---:|---:|---:|---:|"]
    for i,x in enumerate(ck):
        if x.get("phase") not in TEARDOWN:continue
        prior=ck[i-1]["live"] if i else x["live"]
        lines.append(f"| {x['phase']} | {mib(x['live'])} | {mib(prior-x['live'])} | {mib(x['usable'])} | {x['count']} | {rss(get(rs,i,'anon_kib'))} / {rss(get(rs,i,'rss_kib'))} |")
    lines.append(f"\nUnknown frees/reallocs at final checkpoint: {ck[-1]['unknown_frees']}/{ck[-1]['unknown_reallocs']}. Residual tracked allocations are not automatically leaks.")
    ce=p.get("census",[])
    if ce:
        lines+=["","| Snapshot | DOM nodes (directly box-referenced) | Style map entries (directly box-referenced) | Boxes / text boxes | Shared vectors | Paint layout headers |","|---|---:|---:|---:|---:|---:|"]
        for x in ce:
            lines.append(f"| {x['point']} | {x['dom_nodes']} ({x['dom_direct']}) | {x['style_map_entries']} ({x['style_map_direct']}) | {x['boxes']} / {x['text_boxes']} | {x['vectors']} | {x['paint_layouts']} |")
    if c!="wikipedia-486":continue
    rows=[x for x in p.get("buckets",[]) if x.get("point")=="last_idle"]
    lines+=["","### Wikipedia census: direct attribution at final idle","","Globally deduplicated exact tracked allocation bases. Untracked/opaque pointers are not assigned guessed sizes.","","| Family | Requested KiB | Usable KiB | Tracked bases | Untracked bases |","|---|---:|---:|---:|---:|"]
    for x in sorted(rows,key=lambda x:x["requested"],reverse=True):
        lines.append(f"| {x['kind']} | {x['requested']/1024:.1f} | {x['usable']/1024:.1f} | {x['tracked']} | {x['untracked']} |")
    total=sum(x["requested"] for x in rows);last=get(ck,len(PREFIX)+len(SCROLLS)-1,"live")
    lines.append(f"\nDirect tracked census: {mib(total)} MiB; remaining tracked live heap outside these direct claims: {mib(last-total if last is not None else None)} MiB.")
    for phase in ("release","output"):
        groups=defaultdict(lambda:[0,0])
        for x in p.get("sites",[]):
            if x.get("phase")==phase:
                g=groups[x["origin"],x["symbol"]];g[0]+=x["live"];g[1]+=x["count"]
        lines+=["",f"### Largest Wikipedia live allocation sites: {phase}","","| Original phase | Symbol | Requested KiB | Blocks |","|---|---|---:|---:|"]
        for (origin,s),(live,count) in sorted(groups.items(),key=lambda kv:kv[1][0],reverse=True)[:20]:
            lines.append(f"| {origin} | {s.replace('|','/')} | {live/1024:.1f} | {count} |")
boot_checks={g["variant"]:goodboot(g) for g in guests}
probe=read("m05-probe.log")
ok=(all(boot_checks.values()) and bool(symbols) and "M02_PROBE_OK" in probe and "M05_PROBE_OK" in probe
    and all(ch["complete"] and ch["matching_frames"]==18 and ch["stage"] and ch["profile"] and ch["census"] for ch in checks.values()))
lines+=["",f"Boot gates: {boot_checks}.",f"Diagnostic CRC matches: {sum(ch['matching_frames'] for ch in checks.values())}/{len(CASES)*len(SCROLLS)*2}.",f"Acceptance: {ok}.",""]
(res/"summary.md").write_text("\n".join(lines))
(res/"results.json").write_text(json.dumps(dict(acceptance=ok,boot_checks=boot_checks,checks=checks,guests=guests),indent=2))
print("\n".join(lines))
sys.exit(not ok)
