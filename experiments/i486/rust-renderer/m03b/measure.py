"""Identical M03 control and two early-release candidates. Cold boot each RAM-limited trial."""
import json,subprocess,sys,time
from pathlib import Path
out=Path(sys.argv[1]).resolve()
kernel=Path(sys.argv[2]).resolve()
root=out/"rootfs";results=out/"results"
cases=json.loads((results/"manifest.json").read_text())
variants=("weststar-vector","weststar-vector-stage","weststar-author","weststar-author-stage","weststar-all","weststar-all-stage")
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
    print(f"M03B GUEST {label} ({ram} MiB) done={'M01_DONE' in raw} results={raw.count('M01_RESULT')}",flush=True)
ready=[m["id"] for m in cases if m["status"]=="ready"]
run(128,[(c,v) for c in ready for v in variants],600)
# One fresh boot per candidate: eliminate warm-cache ordering bias.
if "wikipedia-486" in ready:
    for v in ("weststar-vector","weststar-author","weststar-all"):
        run(16,[("wikipedia-486",v),("blank",v)],145,label="16-"+v)
    # If even the full early-release candidate fails, locate the last measured
    # processing stage. This is diagnostic, not the plain-binary outcome.
    final=(results/"guest-16-weststar-all.log").read_text(errors="replace")
    if not any(line.startswith("M01_RESULT case=wikipedia-486 ") and "protocol=1 rc=0" in line and "timeout=0" in line for line in final.splitlines()):
        run(16,[("wikipedia-486","weststar-all-stage")],145,label="16-weststar-all-stage")
