"""Require complete measured sessions, true RSS reduction and unchanged frames."""
import bisect,json,re,sys
from collections import defaultdict
from pathlib import Path
from plan import CASES,VARIANTS,SCROLLS,PREFIX,TEARDOWN,PHASES,COLD_CASES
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
def goodboot(g,ram=128,cases=CASES):
    return (g["done"] and g["boot"].get("machine")=="i486" and g["boot"].get("swap_kib")==0
            and (110 if ram==128 else 8)*1024<=g["boot"].get("memtotal_kib",0)<=ram*1024 and (ram==16 or g["calibration"].get("ok")==1)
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
def mib(x):return f"{x/1048576:.3f}" if x is not None else "—"
def rss(x):return f"{x/1024:.3f}" if x is not None else "—"
def get(l,i,k):return l[i].get(k) if -len(l)<=i<len(l) else None
def live(r,idx):return get(r.get("checkpoints",[]),idx,"live")
def anon(r,idx):return get(r.get("frames",[]),idx,"idle_anon_kib")
def saving(old,new):return old-new if old is not None and new is not None else None
def peak(r):return max([r.get("result",{}).get("peak_rss_kib",-1)]+[f.get("hwm_kib",-1) for f in r.get("frames",[])])
def drift(r):
    a,b=anon(r,6),anon(r,8)
    return None if a is None or b is None else b-a
gs=[guest(v) for v in VARIANTS];cold=[guest(f"cold-{i}") for i in (1,2)]
boots={g["variant"]:goodboot(g) for g in gs}
boots.update({g["variant"]:goodboot(g,16,COLD_CASES) for g in cold})
lines=["# M06 — compact CSS values","",
"Same pinned i486 Linux, no swap. Plain control and compact candidate have independent 128 MiB boots; profiled siblings run separately. Two cold candidate boots at 16 MiB. The original M05 census counts value *headers*, not payload sidecars: net savings come from total tracked heap and uninstrumented RSS, not a misleading header-only subtotal.","",
"| Case | CRC parity / 27 | Profile + census | Plain final anon MiB old → new | Plain peak MiB old → new | Tracked release MiB old → new | Tracked final idle MiB old → new |",
"|---|---:|---|---|---|---|---|"]
checks={}
for key in CASES:
    a,b,p,q=[g["runs"].get(key,{}) for g in gs]
    n=match(a,b)+match(a,p)+match(a,q)
    prof=profile_ok(p) and profile_ok(q) and census_ok(p) and census_ok(q)
    valid=all(complete(r,v,key) for r,v in zip((a,b,p,q),VARIANTS))
    i=len(PREFIX)-1;j=i+len(SCROLLS)
    old,new=live(p,i),live(q,i);olast,nlast=live(p,j),live(q,j)
    ch=dict(complete=valid,parity=n,profile=prof,release_saved=saving(old,new),idle_saved=saving(olast,nlast),anon_saved_kib=saving(anon(a,-1),anon(b,-1)))
    checks[key]=ch
    lines.append(f"| {key} | {n}/27 | {prof} | {rss(anon(a,-1))} → {rss(anon(b,-1))} | {rss(peak(a))} → {rss(peak(b))} | {mib(old)} → {mib(new)} | {mib(olast)} → {mib(nlast)} |")
wiki=checks["wikipedia-486"]
memory=all(wiki[k] is not None and wiki[k]>=n for k,n in (("release_saved",524288),("idle_saved",524288),("anon_saved_kib",512)))
lines+=["",f"Wikipedia net savings gate (≥512 KiB each at release, final tracked idle and plain anonymous idle): **{memory}**.","","## Independent cold 16 MiB boots","","| Trial | Case | CRC parity / 9 | Peak MiB | Anon final MiB | Warm revisit drift KiB | Complete |","|---|---|---:|---:|---:|---:|---|"]
coldchecks=[]
for g in cold:
    for key in COLD_CASES:
        r=g["runs"].get(key,{});a=gs[0]["runs"].get(key,{})
        parity=match(a,r);d=drift(r)
        valid=complete(r,VARIANTS[1],key) and parity==9 and d is not None and d<=256
        coldchecks.append(valid)
        lines.append(f"| {g['variant']} | {key} | {parity}/9 | {rss(peak(r))} | {rss(anon(r,-1))} | {d} | {valid} |")
replay=json.loads(read("replay.json") or "[]")
frames=[f for row in replay for f in row.get("frames",[])]
replay_ok=len(replay)==228 and len(frames)==964 and all(row.get("match") for row in replay) and all(f.get("match") for f in frames)
probe=read("m06-probe.log")
size=re.search(r"M06_SIZE header_bytes=(\d+)",probe)
probe_ok=bool(size and int(size[1])<=96 and "M06_PROBE_OK" in probe and "M03_PROBE_OK" in read("sharing-probe.log") and "M05_PROBE_OK" in read("m05-probe.log"))
ok=all(boots.values()) and all(coldchecks) and all(c["complete"] and c["parity"]==27 and c["profile"] for c in checks.values()) and memory and replay_ok and probe_ok
lines+=["",f"Compact header bytes (old i486: 892): {size[1] if size else 'missing'}. Payload and existing sharing probes: {probe_ok}.",
        f"Bytewise renderer parity: {sum(bool(f.get('match')) for f in frames)}/{len(frames)} frames (expected 964), 228 sessions expected: {replay_ok}.",
        f"Boot gates: {boots}.",f"Acceptance: **{ok}**.","",
        "This does not assert 8 MiB operation, real-hardware speed, new CSS conformance or a completed browser. The font-size lost-reference fix is included in the measured candidate; it is not independently apportioned."]
(res/"summary.md").write_text("\n".join(lines)+"\n")
(res/"results.json").write_text(json.dumps(dict(acceptance=ok,boot_checks=boots,checks=checks,cold_checks=coldchecks,guests=gs+cold,replay_ok=replay_ok,probe_ok=probe_ok),indent=2))
print("\n".join(lines))
sys.exit(not ok)
