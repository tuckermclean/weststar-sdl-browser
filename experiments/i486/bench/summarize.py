#!/usr/bin/env python3
"""Keep all observations; distinguish failed runs, missing evidence, and over-budget."""
from pathlib import Path
import sys,json,csv,statistics
p=Path(sys.argv[1])
host={(r["engine"],r["fixture"]):r for r in json.loads((p/"host-smoke.json").read_text())}
kernel=(p/"kernel-profile.txt").read_text().strip()
rows=[]; summaries=[]; incomplete=False
def fields(line):
    return dict(x.split("=",1) for x in line.split()[1:] if "=" in x)
for cpu,ram,limit in (("486",16,6144),("pentium",32,16384)):
    for engine in ("weststar","stele"):
        log=p/f"{cpu}-{ram}-{engine}.serial.log"
        lines=log.read_text(errors="replace").splitlines() if log.exists() else []
        guest=[fields(l) for l in lines if l.startswith("BENCH_GUEST ")]
        found=[fields(l) for l in lines if l.startswith("BENCH_RESULT ")]
        expected={(c,str(r)) for c in ("w06","article","stress") for r in range(1,4)}
        complete=(len(guest)==1 and guest[0].get("engine")==engine and 0<int(guest[0]["memtotal_kib"])<=ram*1024 and int(guest[0]["swap_kib"])==0 and len(found)==9 and {(r["fixture"],r["rep"]) for r in found}==expected and all(r["engine"]==engine for r in found) and any(l=="BENCH_DONE ok=1" for l in lines))
        incomplete |= not complete
        for r in found:
            h=host.get((engine,r["fixture"]),{})
            r.update(kernel=kernel,cpu=cpu,ram_mib=ram,rss_limit_kib=limit,guest_complete=complete,memtotal_kib=guest[0]["memtotal_kib"] if guest else "",swap_kib=guest[0]["swap_kib"] if guest else "")
            r["output_matches_host"]=r["valid"]=="1" and h.get("valid",False) and r["fnv32"]==h.get("fnv32")
            r["rss_within_target"]=r["valid"]=="1" and 0<int(r["rss_kib"])<=limit
            rows.append(r)
        for case in ("w06","article","stress"):
            group=[r for r in rows if r["cpu"]==cpu and r["engine"]==engine and r["fixture"]==case]
            ok=[r for r in group if r["valid"]=="1" and r["rc"]=="0" and int(r["rss_kib"])>0]
            summary=dict(kernel=kernel,cpu=cpu,ram_mib=ram,engine=engine,fixture=case,guest_complete=complete,successful=len(ok),observed=len(group),
                         peak_rss_kib=max((int(r["rss_kib"]) for r in ok),default=None),
                         median_elapsed_ms=statistics.median(int(r["elapsed_us"])/1000 for r in ok) if ok else None,
                         all_outputs_match_host=len(ok)==3 and all(r["output_matches_host"] for r in ok),
                         rss_target_met=len(ok)==3 and all(r["rss_within_target"] for r in ok))
            summaries.append(summary);print(json.dumps(summary))
(p/"guest-results.json").write_text(json.dumps(rows,indent=2)+"\n")
(p/"summary.json").write_text(json.dumps(summaries,indent=2)+"\n")
if rows:
    with (p/"guest-results.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
# Infrastructure incompleteness fails CI; individual engine failures and resource
# budget misses are comparative results, not grounds to hide the other engine.
sys.exit(1 if incomplete else 0)
