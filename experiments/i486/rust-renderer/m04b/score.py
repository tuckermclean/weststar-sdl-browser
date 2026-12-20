"""Preserve M04 acceptance and add mapping/fault diagnostics."""
from pathlib import Path
import json,re,subprocess,sys
out=Path(sys.argv[1]);res=out/"results";res.mkdir(parents=True,exist_ok=True)
prev=Path(__file__).resolve().parent.parent/"m04"
prior=subprocess.run([sys.executable,str(prev/"score.py"),str(out)],check=False)
def fields(s):
    return {k:int(v) if re.fullmatch(r"-?\d+",v) and k!="crc32" else v for k,v in re.findall(r"(\w+)=([^\s]+)",s)}
def read(label):
    p=res/f"guest-{label}.log";raw=p.read_text(errors="replace") if p.exists() else ""
    runs=[];r=None;boot={}
    for line in raw.splitlines():
        if line.startswith("M01_BOOT "):boot=fields(line)
        elif line.startswith("M04_START "):
            r=dict(start=fields(line),vm=[],wait={},frames=[],result={},maps=0,map_bytes=0);runs.append(r)
        elif r is not None:
            if line.startswith("M04B_VM "):r["vm"].append(fields(line))
            elif line.startswith("M04B_MAP bytes="):
                r["maps"]+=1;r["map_bytes"]+=fields(line)["bytes"]
            elif line.startswith("M04B_WAIT "):r["wait"]=fields(line)
            elif line.startswith("M04_FRAME "):r["frames"].append(fields(line))
            elif line.startswith("M04_RESULT "):r["result"]=fields(line);r=None
    return dict(label=label,done="M01_DONE" in raw,boot=boot,runs=runs,errors=raw.count("M04B_MAP_ERROR"))
def delta(r,key):
    a=next((v for v in r.get("vm",[]) if v["phase"]=="start"),{}).get(key,-1)
    b=next((v for v in reversed(r.get("vm",[])) if v["phase"]=="finish"),{}).get(key,-1)
    return b-a if a>=0 and b>=a else None
def secs(ms):return f"{ms/1000:.2f}" if ms is not None and ms>=0 else "—"
def wiki(g):return next((r for r in g["runs"] if r["start"]["case"]=="wikipedia-486"),{})
def logged(g,r):
    return (g["done"] and g["boot"].get("machine")=="i486" and g["boot"].get("swap_kib")==0 and
            bool(r.get("result")) and r.get("wait",{}).get("major_faults",-1)>=0 and
            any(v.get("phase")=="start" for v in r.get("vm",[])) and any(v.get("phase")=="finish" for v in r.get("vm",[])))
guests=[read(label) for label in ("16-control","16-a","16-b","16-stage","128")]
lines=["","## M04b — immutable mapped raster measurements","",
       "All M04 success criteria still apply, including the original 90-second frame watchdog. Same-run heap-copy control is diagnostic: it need not pass the 16 MiB gate.","",
       "| Trial | Frames | Mapped sources created | Peak KiB | Major faults | Direct scan pages | Direct steal pages | CPU user/sys s | Session s | Watchdog |",
       "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
for g in guests:
    r=wiki(g);d=r.get("result",{});w=r.get("wait",{})
    lines.append(f"| {g['label']} | {len(r.get('frames',[]))}/17 | {r.get('maps',0)} | {d.get('peak_rss_kib','?')} | {w.get('major_faults','?')} | {delta(r,'pgscan_direct')} | {delta(r,'pgsteal_direct')} | {secs(w.get('user_ms'))}/{secs(w.get('sys_ms'))} | {secs(d.get('elapsed_ms'))} | {d.get('timeout','?')} |")
lines+=["","Major fault counts are process-level wait4 readings. Direct scan/steal are global guest deltas; missing or nonmonotonic counters are shown as None. Elapsed time includes paint/data transfer. Map bytes count all map creations, not peak simultaneous mappings.",""]
logs=res/"replay-logs"
host_maps=0;host_errors=0
if logs.exists():
    for p in logs.glob("*.session.log"):
        raw=p.read_text(errors="replace")
        host_maps+=raw.count("M04B_MAP bytes=");host_errors+=raw.count("M04B_MAP_ERROR")
probe=(res/"mmap-probe.log").read_text(errors="replace") if (res/"mmap-probe.log").exists() else ""
probe_ok="M04B_PROBE_OK" in probe
control=wiki(guests[0])
pressure_ok=all(logged(g,wiki(g)) for g in guests[:4])
map_ok=host_maps>0 and host_errors==0 and all(g["errors"]==0 for g in guests) and control.get("maps")==0 and all(wiki(g).get("maps",0)>0 for g in guests[1:3])
ok=(prior.returncode==0 and probe_ok and pressure_ok and map_ok)
lines += [f"Mapped host surface creations: {host_maps}; host map errors: {host_errors}.",
          f"Probe: {probe_ok}; required control and cold diagnostic logs: {pressure_ok}; mapped path exercised without map failures: {map_ok}.",
          f"M04b acceptance: {ok}.",""]
p=res/"summary.md"
with p.open("a") as f:f.write("\n".join(lines))
p=res/"results.json"
base=json.loads(p.read_text()) if p.exists() else {}
base.update(m04_acceptance=base.get("acceptance",False),acceptance=ok,mmap_diagnostics=dict(
    probe=probe_ok,pressure_ok=pressure_ok,map_ok=map_ok,host_maps=host_maps,host_errors=host_errors,guests=guests))
p.write_text(json.dumps(base,indent=2))
print("\n".join(lines))
sys.exit(not ok)
