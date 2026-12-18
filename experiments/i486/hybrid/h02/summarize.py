#!/usr/bin/env python3
import csv, statistics, sys
from pathlib import Path
ev=Path(sys.argv[1])
rows=[];boots=[];bad=False
def attrs(s):return dict(x.split("=",1) for x in s.split() if "=" in x)
for ram in (32,16,8):
    for engine in ("stele","hybrid"):
        p=ev/f"{engine}-{ram}.serial.log"
        lines=p.read_text(errors="replace").splitlines() if p.exists() else []
        guest=next((attrs(l.split("H02_GUEST ",1)[1]) for l in lines if "H02_GUEST " in l),None)
        done=any("H02_DONE ok=1" in l for l in lines)
        current=None;got=[]
        for l in lines:
            if "H02_BEGIN " in l:
                current=attrs(l.split("H02_BEGIN ",1)[1]);current["ram_mib"]=ram
            elif current is not None and "H02_PHASE " in l:
                v=attrs(l.split("H02_PHASE ",1)[1])
                if v.get("stage") in ("first","bottom","back"):
                    current[v["stage"]+"_us"]=int(v["elapsed_us"])
                    current[v["stage"]+"_pixels"]=int(v["marker_pixels"])
            elif current is not None and "H02_RESULT " in l:
                current.update(attrs(l.split("H02_RESULT ",1)[1]))
                current["valid"]=int(int(current["rc"])==0 and all(current.get(stage+"_pixels",0)>=20000 for stage in ("first","bottom","back")))
                rows.append(current);got.append(current);current=None
        complete=guest is not None and guest.get("swap_kib")=="0" and guest.get("bpp")=="16" and done and any('H02_TIMER_OK' in l for l in lines) and len(got)==9
        boots.append((ram,engine,guest,complete,got))
        # 8 MiB is exploratory; do not mistake a failure to boot for an engine failure.
        if ram>=16 and (not complete or sum(x['valid'] for x in got)!=9):bad=True
fields=["ram_mib","engine","fixture","rep","valid","rc","timeout","first_us","bottom_us","back_us","first_pixels","bottom_pixels","back_pixels","sampled_tree_rss_kib","wait4_maxrss_kib","samples","wall_us","user_us","sys_us","available_before_kib","available_min_kib","available_after_kib"]
with (ev/"results.csv").open("w",newline="") as f:
    w=csv.DictWriter(f,fieldnames=fields,extrasaction="ignore");w.writeheader();w.writerows(rows)
print("# H02 — i486 system guest, 640×480 RGB565 framebuffer")
print("\nNo X server, no swap. 3 launches per fixture. Boot memory is guest MemTotal, not nominal RAM. Failures are data, not passing renders.")
print("\n| RAM MiB | Engine | Guest MemTotal KiB | Guest avail at boot KiB | Results | Valid |")
print("|---:|---|---:|---:|---:|---:|")
for ram,e,g,complete,got in boots:
    print(f"| {ram} | {e} | {g.get('memtotal_kib','?') if g else '—'} | {g.get('available_kib','?') if g else '—'} | {len(got)}/9"+(" (incomplete)" if not complete else "")+f" | {sum(x['valid'] for x in got)} |")
print("\n| RAM MiB | Engine | Page | Valid/3 | First ms | Bottom ms | Back ms | Peak sampled tree RSS KiB | Lowest MemAvailable KiB |")
print("|---:|---|---|---:|---:|---:|---:|---:|---:|")
for ram,e,g,complete,got in boots:
    for fixture in ("simple","article","stress"):
        cases=[x for x in got if x["fixture"]==fixture]
        valid=[x for x in cases if x["valid"]]
        def med(k):return f"{statistics.median(int(x[k]) for x in valid)/1000:.1f}" if valid else "—"
        def extreme(k,fn):return str(fn(int(x[k]) for x in valid)) if valid else "—"
        print(f"| {ram} | {e} | {fixture} | {len(valid)}/3 | {med('first_us')} | {med('bottom_us')} | {med('back_us')} | {extreme('sampled_tree_rss_kib',max)} | {extreme('available_min_kib',min)} |")
print("\nPhase times are medians of successful marker-checked presents, excluding the 100ms dwell and marker scan. RSS is the largest sampled sum for live parent/descendants; it can overcount shared pages and miss short spikes. MemAvailable is a whole-guest sampled low-water mark. wait4 lifetime max RSS and individual runs are in results.csv. QEMU TCG timings are comparative, not MHz-specific hardware timings. An incomplete guest/log is unmeasured, not an engine failure.")
sys.exit(1 if bad else 0)
