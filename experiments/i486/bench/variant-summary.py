#!/usr/bin/env python3
"""Summarize controlled comparisons; profile runs are not performance results."""
from pathlib import Path
import sys,json,statistics,hashlib,bisect
p=Path(sys.argv[1])
variants=("baseline","io","cacheoff","glyph","lto","combined","profile")
cases=("w06","article","stress")
def fields(l):
    return dict(t.split("=",1) for t in l.split()[1:] if "=" in t)
def fnv(path):
    h=2166136261
    for x in path.read_bytes():h=((h^x)*16777619)&0xffffffff
    return f"{h:08x}"
basehash={c:fnv(p/f"baseline-{c}.ppm") for c in cases}
rows=[];bad=False
for n in variants:
    lines=(p/f"{n}.serial.log").read_text(errors="replace").splitlines()
    guest=[fields(l) for l in lines if l.startswith("BENCH_GUEST ")]
    results=[fields(l) for l in lines if l.startswith("BENCH_RESULT ")]
    ok=len(guest)==1 and int(guest[0]["swap_kib"])==0 and 0<int(guest[0]["memtotal_kib"])<=16384 and "BENCH_DONE ok=1" in lines and len(results)==9 and {(r["fixture"],r["rep"]) for r in results}=={(c,str(i)) for c in cases for i in (1,2,3)}
    for c in cases:
        g=[r for r in results if r["fixture"]==c]
        valid=len(g)==3 and all(r["rc"]=="0" and r["valid"]=="1" and int(r["rss_kib"])>0 and r["fnv32"]==basehash[c] for r in g)
        bad |= not(ok and valid)
        row=dict(variant=n,fixture=c,bytes=int((p/f"{n}.bytes").read_text()),guest_complete=ok,exact_guest_output=valid,diagnostic_only=n=="profile",
                 peak_rss_kib=max((int(r["rss_kib"]) for r in g),default=None),
                 median_elapsed_ms=statistics.median(int(r["elapsed_us"])/1000 for r in g) if g else None,
                 median_user_ms=statistics.median(int(r["user_us"])/1000 for r in g) if g else None,
                 median_sys_ms=statistics.median(int(r["sys_us"])/1000 for r in g) if g else None)
        rows.append(row)
for row in rows:
    base=next(r for r in rows if r["variant"]=="baseline" and r["fixture"]==row["fixture"])
    if not row["diagnostic_only"] and row["exact_guest_output"] and base["exact_guest_output"]:
        for k in ("bytes","peak_rss_kib","median_elapsed_ms"):
            row[k+"_delta_pct"]=round(100*(row[k]/base[k]-1),2) if base[k] else None
    print(json.dumps(row),flush=True)
(p/"optimization-summary.json").write_text(json.dumps(rows,indent=2)+"\n")
# Resolve wrapped allocator return PCs to containing symbols. Profile is a
# separate link, so do not symbolize it against baseline/optimized binaries.
symbols=[]
for l in (p/"profile.symbols").read_text().splitlines():
    parts=l.split(maxsplit=3)
    if len(parts)==4 and parts[2] in ("t","T","w","W"):
        try:symbols.append((int(parts[0],16),int(parts[1],16),parts[3]))
        except ValueError:pass
symbols.sort();addrs=[s[0] for s in symbols]
profile=[]
for l in (p/"profile.serial.log").read_text(errors="replace").splitlines():
    if l.startswith("W07_PHASE "):profile.append(dict(kind="phase",**fields(l)))
    if l.startswith("W07_SITE "):
        r=fields(l);pc=int(r["pc"],16)-1;i=bisect.bisect_right(addrs,pc)-1
        r["symbol"]=symbols[i][2] if i>=0 and pc<symbols[i][0]+symbols[i][1] else "unresolved"
        profile.append(dict(kind="site",**r))
(p/"allocation-profile.json").write_text(json.dumps(profile,indent=2)+"\n")
if not any(r["kind"]=="phase" and r.get("end")=="paint" and int(r["rss_kib"])>0 for r in profile):bad=True
# Show first-run phase/site results in CI (full data is in the artifact).
for r in profile[:100]:print(json.dumps(r),flush=True)
# Largest named resident sections/functions are useful even before profiling.
for n in ("baseline","lto","combined"):
    syms=[]
    for l in (p/f"{n}.symbols").read_text().splitlines():
        a=l.split(maxsplit=3)
        if len(a)==4:
            try:syms.append((int(a[1],16),a[2],a[3]))
            except ValueError:pass
    (p/f"{n}-largest-symbols.txt").write_text("\n".join(f"{z:9d} {t} {s}" for z,t,s in sorted(syms,reverse=True)[:80])+"\n")
sys.exit(1 if bad else 0)
