#!/usr/bin/env python3
import csv, statistics, sys
from pathlib import Path
ev=Path(sys.argv[1]);rows=[];bad=False
def attrs(s):return dict(x.split("=",1) for x in s.split() if "=" in x)
print("# S01: Southstar parse and native CSS cascade extraction, not a renderer")
print("\nFull system QEMU i486, no swap, same kernel and HTML fixtures as H02; stages exclude dwell, file read and process launch.")
print("\n| Probe | RAM MiB | Page | Valid/3 | Parse ms | Sheet ms | Cascade ms | Peak RSS KiB | Min available KiB |")
print("|---|---:|---|---:|---:|---:|---:|---:|---:|")
for mode in ("parser","cascade"):
    for ram in (32,16,8):
        p=ev/f"{mode}-{ram}.serial.log"
        lines=p.read_text(errors="replace").splitlines() if p.exists() else []
        guest=next((attrs(l.split("S01_GUEST ",1)[1]) for l in lines if "S01_GUEST " in l),{})
        done=any("S01_DONE ok=1" in l for l in lines)
        timer=any("S01_TIMER_OK" in l for l in lines)
        current=None;got=[]
        for l in lines:
            if "S01_BEGIN " in l:
                current=attrs(l.split("S01_BEGIN ",1)[1]);current["ram_mib"]=ram
            elif current is not None and "S01_STAGE " in l:
                v=attrs(l.split("S01_STAGE ",1)[1])
                if v.get("stage") in ("parse","stylesheet","cascade"):
                    current[v["stage"]+"_us"]=int(v["elapsed_us"])
                    for k in ("nodes","styled_nodes","sheets","bytes"):
                        if k in v:current[k]=int(v[k])
            elif current is not None and "S01_RESULT " in l:
                current.update(attrs(l.split("S01_RESULT ",1)[1]))
                current["valid"]=int(current["rc"]=="0" and current.get("nodes",0)>1 and (mode=="parser" or current.get("styled_nodes",0)>0) and "parse_us" in current and (mode=="parser" or all(s+"_us" in current for s in ("stylesheet","cascade"))))
                got.append(current);rows.append(current);current=None
        complete=guest.get("swap_kib")=="0" and done and timer and len(got)==9
        if ram>=16 and (not complete or sum(x["valid"] for x in got)!=9):bad=True
        for f in ("simple","article","stress"):
            cases=[r for r in got if r["fixture"]==f];ok=[r for r in cases if r["valid"]]
            def med(k):return f"{statistics.median(x[k] for x in ok)/1000:.2f}" if ok and all(k in x for x in ok) else "—"
            def extreme(k,fn):return str(fn(int(x[k]) for x in ok)) if ok else "—"
            print(f"| {mode} | {ram} | {f} | {len(ok)}/3"+(" (unmeasured)" if not complete else "")+f" | {med('parse_us')} | {med('stylesheet_us')} | {med('cascade_us')} | {extreme('sampled_tree_rss_kib',max)} | {extreme('available_min_kib',min)} |")
fields=sorted(set(k for r in rows for k in r))
with (ev/"results.csv").open("w",newline="") as f:
    if fields:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
print("\nThese are only parser/DOM/cascade measurements, not first paint and not comparable to H02 browser RSS. Parser uses a minimal TreeSink; cascade uses the real Southstar DOM. No external CSS, images or JS executed. 8 MiB is exploratory.")
sys.exit(1 if bad else 0)
