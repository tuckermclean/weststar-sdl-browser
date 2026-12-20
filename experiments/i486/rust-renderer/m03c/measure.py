"""Identical M03 control and two early-release candidates. Cold boot each RAM-limited trial."""
import json,subprocess,sys,time
from pathlib import Path
out=Path(sys.argv[1]).resolve()
kernel=Path(sys.argv[2]).resolve()
root=out/"rootfs";results=out/"results"
cases=json.loads((results/"manifest.json").read_text())
plain=("weststar-all","weststar-band128","weststar-band64","weststar-band32")
variants=tuple(v for p in plain for v in (p,p+"-stage"))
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
    print(f"M03C GUEST {label} ({ram} MiB) done={'M01_DONE' in raw} results={raw.count('M01_RESULT')}",flush=True)
ready=[m["id"] for m in cases if m["status"]=="ready"]
run(128,[(c,v) for c in ready for v in variants],900)
# Each candidate starts in a fresh swapless 16 MiB guest; same input/order.
if "wikipedia-486" in ready:
    for v in plain:
        run(16,[("wikipedia-486",v),("blank",v)],180,label="16-"+v)
    # Instrument the 64-row candidate separately, regardless of its result.
    run(16,[("wikipedia-486","weststar-band64-stage")],180,label="16-weststar-band64-stage")
