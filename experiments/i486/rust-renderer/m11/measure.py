"""Independent boots of M09, M11, markers and high-RAM-only profilers."""
import json,subprocess,sys,time
from pathlib import Path
from plan import CASES,VARIANTS,TRIALS
out=Path(sys.argv[1]).resolve()
kernel=Path(sys.argv[2]).resolve()
root=out/"rootfs";results=out/"results"
cases=json.loads((results/"manifest.json").read_text())
def run(ram,jobs,seconds,label=None):
    label=label or str(ram)
    (root/"jobs").write_text("".join(f"{key} {variant} 800 480\n" for key,variant in jobs))
    disk=out/f"guest-{label}.ext2";disk.unlink(missing_ok=True)
    size=int(subprocess.check_output(["du","-sm",str(root)]).split()[0])+24
    subprocess.run(["truncate","-s",f"{size}M",str(disk)],check=True)
    subprocess.run(["mke2fs","-q","-F","-t","ext2","-d",str(root),str(disk)],check=True)
    args=["qemu-system-i386","-machine","pc,accel=tcg","-cpu","486","-m",str(ram),"-smp","1",
          "-display","none","-monitor","none","-serial","stdio","-nic","none","-no-reboot",
          "-kernel",str(kernel),"-append","root=/dev/vda ro init=/init console=ttyS0,115200 loglevel=4 panic=5",
          "-drive",f"file={disk},format=raw,if=none,id=guestdisk,readonly=on",
          "-device","virtio-blk-pci,drive=guestdisk,disable-modern=on"]
    log=results/f"guest-{label}.log"
    host=dict(ram=ram,label=label,host_timeout=False)
    try:
        with log.open("wb") as f:
            p=subprocess.Popen(args,stdout=f,stderr=subprocess.STDOUT)
            until=time.monotonic()+seconds
            try:
                while p.poll() is None and time.monotonic()<until:
                    if b"M01_DONE" in log.read_bytes():break
                    time.sleep(.5)
                host["host_timeout"] = p.poll() is None and b"M01_DONE" not in log.read_bytes()
                host["pre_stop_exit"] = p.poll()
            finally:
                if p.poll() is None:
                    p.terminate()
                    try:p.wait(timeout=5)
                    except subprocess.TimeoutExpired:p.kill();p.wait()
    finally:
        disk.unlink(missing_ok=True)
    raw=log.read_text(errors="replace")
    host["done"] = "M01_DONE" in raw.splitlines()
    (results/f"host-{label}.json").write_text(json.dumps(host,indent=2))
    print(f"M11 GUEST {label} ({ram} MiB) done={'M01_DONE' in raw} sessions={raw.count('M04_RESULT')}",flush=True)
ready={m["id"] for m in cases if m["status"]=="ready"}
assert set(CASES)<=ready,ready
# Hash all inputs and binaries before/after the matrix to guarantee an
# unchanged workload across variants. Do not assume Wikipedia is identical
# to the separately acquired snapshot in earlier runs.
import hashlib
paths=[kernel,root/"init"]+[root/"binaries"/v for v in VARIANTS]
paths+=sorted(p for c in CASES for p in (root/"corpus"/c).rglob("*") if p.is_file())
def hashes():return {str(p.relative_to(out) if p.is_relative_to(out) else p.name):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
original=hashes()
(results/"hashes.json").write_text(json.dumps(original,indent=2))
for label,ram,variant,cases in TRIALS:
    run(ram,[(c,variant) for c in cases],900 if ram==128 else 240,label=label)
assert hashes()==original,"workload changed during matrix"
