"""Host-paced QEMU 486 guest smoke. Extract disk screenshots even from failed trials."""
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

kernel, disk, results = map(Path, sys.argv[1:])
results.mkdir(parents=True, exist_ok=True)
rows = []
for ram in (64, 16):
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
    (trial/"command.json").write_text(json.dumps(args))
    p = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=(trial/"qemu.log").open("w"))
    deadline=time.monotonic()+240
    try:
        while time.monotonic()<deadline and p.poll() is None:
            s=log.read_text(errors="replace") if log.exists() else ""
            if "M12_GUEST_OK" in s or "M12_GUEST_FAIL " in s:
                break
            time.sleep(.5)
    finally:
        if p.poll() is None:
            p.terminate()
            try: p.wait(timeout=10)
            except subprocess.TimeoutExpired: p.kill(); p.wait()
    logtext=log.read_text(errors="replace") if log.exists() else ""
    print(logtext[-6000:],flush=True)
    subprocess.run(["debugfs","-R",f"rdump /results {trial.resolve()}", str(copy)], check=False)
    for shot in trial.rglob("*.xwd"):
        subprocess.run(["convert", "xwd:"+str(shot), str(shot.with_suffix(".png"))],check=False)
    complete=[case for case in ("simple","wikipedia-486","zen-214","flex-grid") if f"M12_GUEST_READY {case}" in logtext]
    row=dict(ram_mib=ram,complete=complete,guest_ok="M12_GUEST_OK" in logtext,
             clock="host-paced QEMU TCG, not historical 486 timing")
    rows.append(row)
    (results/"guest-summary.json").write_text(json.dumps(rows,indent=2))
    copy.unlink()
    print("M12_GUEST_TRIAL",json.dumps(row),flush=True)
if not rows[0]["guest_ok"]:
    raise SystemExit("64 MiB actual i486 guest smoke did not complete; inspect artifact")
