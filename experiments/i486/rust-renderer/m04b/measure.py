"""Real i486 swapless Linux: multiple commands to one worker per document."""
import json,subprocess,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"m04"))
from plan import GUEST_CASES,STAGE_CASES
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
    try:
        with log.open("wb") as f:
            p=subprocess.Popen(args,stdout=f,stderr=subprocess.STDOUT)
            until=time.monotonic()+seconds
            try:
                while p.poll() is None and time.monotonic()<until:
                    if b"M01_DONE" in log.read_bytes():break
                    time.sleep(.5)
            finally:
                if p.poll() is None:
                    p.terminate()
                    try:p.wait(timeout=5)
                    except subprocess.TimeoutExpired:p.kill();p.wait()
    finally:
        disk.unlink(missing_ok=True)
    raw=log.read_text(errors="replace")
    print(f"M04B GUEST {label} ({ram} MiB) done={'M01_DONE' in raw} sessions={raw.count('M04_RESULT')}",flush=True)
ready=[m["id"] for m in cases if m["status"]=="ready"]
assert set(ready)==set(GUEST_CASES),ready
# Start with Wikipedia in the roomy guest too; each document gets a new
# session, but all scroll commands for that document share a PID.
order=["wikipedia-486"]+[c for c in GUEST_CASES if c!="wikipedia-486"]
run(16,[("wikipedia-486","weststar-session-control")],300,label="16-control")
run(128,[(c,"weststar-session") for c in order]+[(c,"weststar-session-stage") for c in STAGE_CASES],720)
# Two independent uninstrumented cold boots. Diagnostic stage sibling separate.
for label in ("16-a","16-b"):
    run(16,[("wikipedia-486","weststar-session"),("blank","weststar-session")],300,label=label)
run(16,[("wikipedia-486","weststar-session-stage")],300,label="16-stage")
