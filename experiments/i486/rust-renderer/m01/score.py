"""A measurement is valid only if framebuffer hashes match the baseline user-mode run."""
import json,re,sys,zlib
from pathlib import Path
from PIL import Image
out=Path(sys.argv[1]);results=out/"results"
manifest=json.loads((results/"manifest.json").read_text())
cases=[r["id"] for r in manifest if r["status"]=="ready"]
expected={}
for case in cases:
    for variant in ("weststar","weststar-fixes","weststar-cache"):
        png=results/"usermode"/case/(variant+".png")
        if png.exists():
            with Image.open(png) as im:
                assert im.size==(800,480)
                expected[case,variant]=f"{zlib.crc32(im.convert('RGB').tobytes()):08x}"
def parse(line):
    return {k:(v if k in ("case","variant","crc32","machine","release") else int(v)) for k,v in re.findall(r"(\w+)=([^\s]+)",line)}
report=[];boot={};cal={};done={}
for ram in (64,32,16,8):
    path=results/f"guest-{ram}.log"
    raw=path.read_text(errors="replace") if path.exists() else ""
    done[ram]="M01_DONE" in raw
    for line in raw.splitlines():
        if line.startswith("M01_BOOT "):boot[ram]=parse(line)
        elif line.startswith("M01_CALIBRATION "):cal[ram]=parse(line)
        elif line.startswith("M01_RESULT "):
            r=parse(line);r["ram_mib"]=ram
            r["pixel_match"]=expected.get((r["case"],r["variant"]))==r["crc32"]
            r["valid"]=bool(r["protocol"] and r["rc"]==0 and r["signal"]==0 and not r["timeout"]
                and r["bytes"]==800*480*3 and r["pixel_match"] and r["ready_rss_kib"]>0
                and r["ready_anon_kib"]>=0 and r["peak_rss_kib"]>0)
            r["observed_peak_lower_bound_kib"]=max(r["peak_rss_kib"],r["ready_rss_kib"],r["ready_vmhwm_kib"])
            r["ready_file_or_other_rss_kib"]=r["ready_rss_kib"]-r["ready_anon_kib"] if r["ready_rss_kib"]>=0 and r["ready_anon_kib"]>=0 else None
            report.append(r)
summary=["# M01: actual guest memory", "",
    "Guest-kernel wait4 ru_maxrss gives the kernel peak RSS counter (accounting may be batched). smaps_rollup is the precise paint-completion checkpoint. The reported peak lower bound is the maximum of wait4, VmHWM and exact ready RSS. Anonymous vs other resident bytes are not a full subsystem/heap breakdown. All sizes KiB except RAM budgets MiB.",
    "", "| Guest RAM | Booted | Guest MemTotal KiB | No swap | Valid renders / attempted | Finished |",
    "|---:|---|---:|---|---:|---|"]
for ram in (64,32,16,8):
    rows=[r for r in report if r["ram_mib"]==ram];b=boot.get(ram,{})
    attempted=len(cases)*(3 if ram==64 else 1)
    summary.append(f"| {ram} | {bool(b)} | {b.get('memtotal_kib','—')} | {b.get('swap_kib')==0 if b else '—'} | {sum(r['valid'] for r in rows)} / {attempted} | {done[ram]} |")
summary.extend(["","| Case | RAM MiB | Variant | Peak lower bound | Ready RSS | Ready anonymous | Ready other | Guest available before / ready | Result |",
    "|---|---:|---|---:|---:|---:|---:|---:|---|"])
for r in report:
    status="exact pixels" if r["valid"] else f"FAIL rc={r['rc']} sig={r['signal']} timeout={r['timeout']} hash={r['pixel_match']}"
    summary.append(f"| {r['case']} | {r['ram_mib']} | {r['variant']} | {r['observed_peak_lower_bound_kib']} | {r['ready_rss_kib']} | {r['ready_anon_kib']} | {r['ready_file_or_other_rss_kib']} | {r['available_before_kib']} / {r['available_ready_kib']} | {status} |")
summary.extend(["",f"Calibration: {cal.get(64)}", "", "No browser UI, TLS/networking, native compressed image decoding, live website scripting, or X server is included. Guest RAM budget includes this minimal kernel, PID 1 and disk cache, not a complete target distribution. An 8/16 MiB failure is measured evidence, not a harness failure."])
# Strict measurement acceptance: full corpus and exact unmodified renderer in roomy guest.
needed={(c,v) for c in cases for v in ("weststar","weststar-fixes","weststar-cache")}
seen={(r["case"],r["variant"]) for r in report if r["ram_mib"]==64 and r["valid"]}
ok=(len(cases)==len(manifest)==7 and needed==seen and done[64] and cal.get(64,{}).get("ok")==1
    and all(b.get("swap_kib")==0 for b in boot.values()) and 64 in boot)
summary.extend(["",f"Measurement acceptance: {ok}"])
(results/"summary.md").write_text("\n".join(summary)+"\n")
(results/"results.json").write_text(json.dumps(dict(acceptance=ok,boots=boot,calibration=cal,done=done,cases=manifest,rows=report),indent=2))
print("\n".join(summary))
sys.exit(not ok)
