"""Retest the pinned M12 disk without rebuilding Dillo; preserve diagnostics."""
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

kernel, disk, results = (Path(a).resolve() for a in sys.argv[1:])
results.mkdir(parents=True, exist_ok=True)
cases = ("simple", "wikipedia-486", "zen-214", "flex-grid")
rows = []
raw_paths = ("http.log", "xvfb.log", "dillo.log", "blank.xwd", *(c+".xwd" for c in cases))

def dump_guest_files(diskfile, trial):
    # 'debugfs rdump' tries to chown the output to guest root. Individual
    # dumps don't need root and retain the useful logs after a failed boot.
    for name in raw_paths:
        p = trial / name
        p.unlink(missing_ok=True)
        proc = subprocess.run(["debugfs", "-R", f"dump /results/{name} {p}", str(diskfile)],
                              capture_output=True, text=True)
        if p.exists() and p.stat().st_size == 0:
            p.unlink()
        if p.exists() and p.suffix == ".xwd":
            png = p.with_suffix(".png")
            convert = subprocess.run(["convert", "xwd:"+str(p), str(png)], capture_output=True, text=True)
            if convert.returncode:
                (trial / (name+".error")).write_text(convert.stderr)
    for name in ("xvfb.log", "dillo.log", "http.log"):
        p = trial / name
        if p.exists():
            print(f"--- guest {name} (tail) ---\n{p.read_text(errors='replace')[-2000:]}", flush=True)

def signature(p):
    if not p.is_file():
        return None
    cmd = subprocess.run(["identify", "-format", "%wx%h %#", str(p)], capture_output=True,text=True)
    if cmd.returncode or not cmd.stdout.startswith("800x480 "):
        return None
    return cmd.stdout.strip()

def trial_run(ram):
    trial = results / f"guest-{ram}m"
    trial.mkdir(exist_ok=True)
    copy = trial / "disk.ext2"
    shutil.copyfile(disk, copy)
    log = trial / "serial.log"
    args = ["qemu-system-i386", "-machine", "pc,accel=tcg", "-cpu", "486",
            "-m", str(ram), "-display", "none", "-monitor", "none",
            "-serial", f"file:{log}", "-no-reboot", "-nic", "none",
            "-kernel", str(kernel), "-append", "root=/dev/vda rw rootwait console=ttyS0,115200 init=/m12-init panic=1",
            "-drive", f"file={copy},if=virtio,format=raw"]
    (trial/"command.json").write_text(json.dumps(args,indent=2))
    log.unlink(missing_ok=True)
    with (trial/"qemu.log").open("w") as fp:
        p = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=fp)
        deadline=time.monotonic()+150
        try:
            while time.monotonic()<deadline and p.poll() is None:
                s=log.read_text(errors="replace") if log.exists() else ""
                if "M12_GUEST_OK" in s:
                    break
                if "M12_GUEST_FAIL " in s:
                    # The original guest prints FAIL, then syncs the disk.
                    time.sleep(2)
                    break
                if "Kernel panic" in s:
                    break
                time.sleep(.4)
        finally:
            if p.poll() is None:
                p.terminate()
                try: p.wait(timeout=10)
                except subprocess.TimeoutExpired: p.kill(); p.wait()
    logtext=log.read_text(errors="replace") if log.exists() else ""
    print(logtext[-8000:],flush=True)
    dump_guest_files(copy, trial)
    blank = signature(trial/"blank.png")
    complete = []
    metrics = {}
    for case in cases:
        p = trial / (case+".png")
        sig = signature(p)
        m = re.search(rf"M12_GUEST_READY {case}\s*\n(.*?)(?=M12_GUEST_(?:START|SYNC|FAIL|OK)|\Z)",logtext,re.S)
        if m and sig and blank and sig != blank:
            complete.append(case)
            values = re.findall(r"^Vm(HWM|RSS):\s*(\d+)\s*kB",m[1],re.M)
            if len(values)>=4:
                metrics[case]={"dillo":dict((k,int(v)) for k,v in values[:2]),
                               "xvfb":dict((k,int(v)) for k,v in values[2:4])}
            mem = re.findall(r"^(MemAvailable|MemFree|SwapTotal):\s*(\d+)\s*kB", m[1],re.M)
            metrics.setdefault(case,{})["guest_memory_kib"]={k:int(v) for k,v in mem}
    success = "M12_GUEST_OK" in logtext and len(complete)==len(cases)
    failure = re.search(r"M12_GUEST_FAIL ([^\n]+)",logtext)
    panic = re.search(r"Kernel panic[^\n]+",logtext)
    reason = ("complete" if success else
              failure.group(1) if failure else panic.group(0) if panic else
              "guest completion marker without distinct valid screenshots" if "M12_GUEST_OK" in logtext else
              "no completion marker (timeout or emulator exit)")
    row=dict(ram_mib=ram,complete=complete,guest_ok=success,reason=reason,metrics=metrics,
             clock="host-paced QEMU TCG, not historical 486 timing")
    rows.append(row)
    (results/"guest-summary.json").write_text(json.dumps(rows,indent=2))
    copy.unlink()
    print("M12B_GUEST_TRIAL",json.dumps(row),flush=True)
    return success

if not trial_run(64):
    raise SystemExit("64 MiB guest smoke failed; read serial and guest diagnostics")
# Find a useful bracket instead of spending 35 minutes rebuilding for each try.
if trial_run(16):
    if trial_run(12):
        trial_run(8)
else:
    if trial_run(32):
        trial_run(24)
print("M12B_GUEST_SWEEP_OK")
