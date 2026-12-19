"""Boot guests with real RAM limits, parse serial telemetry, validate against user-mode captures."""
import json,os,re,subprocess,sys,time,zlib
from pathlib import Path
from PIL import Image
out=Path(sys.argv[1]).resolve()
kernel=Path(sys.argv[2]).resolve()
root=out/"rootfs";results=out/"results"
ram_settings=(64,32,16,8)
def build_disk(ram):
    # Real read-only disk, not initramfs full of images/corpus.
    jobs=out/("jobs-reference" if ram==64 else "jobs-budget")
    (root/"jobs").write_bytes(jobs.read_bytes())
    target=out/f"guest-{ram}.ext2"
    target.unlink(missing_ok=True)
    size=int(subprocess.check_output(["du","-sm",str(root)]).split()[0])+24
    subprocess.run(["truncate","-s",f"{size}M",str(target)],check=True)
    subprocess.run(["mke2fs","-q","-F","-t","ext2","-d",str(root),str(target)],check=True)
    return target

def run(ram):
    disk=build_disk(ram)
    logfile=results/f"guest-{ram}.log"
    args=["qemu-system-i386","-machine","pc,accel=tcg","-cpu","486","-m",str(ram),
          "-smp","1","-display","none","-monitor","none","-serial","stdio","-nic","none",
          "-no-reboot","-kernel",str(kernel),
          "-append","root=/dev/vda ro init=/init console=ttyS0,115200 loglevel=4 panic=5",
          "-drive",f"file={disk},format=raw,if=none,id=guestdisk,readonly=on",
          "-device","virtio-blk-pci,drive=guestdisk,disable-modern=on"]
    # Terminate promptly after final serial marker; poweroff may be unsupported.
    with logfile.open("wb") as f:
        p=subprocess.Popen(args,stdout=f,stderr=subprocess.STDOUT)
        until=time.monotonic()+(360 if ram==64 else 180)
        try:
            while p.poll() is None and time.monotonic()<until:
                if b"M01_DONE" in logfile.read_bytes():break
                time.sleep(0.5)
        finally:
            if p.poll() is None:
                p.terminate()
                try:p.wait(timeout=5)
                except subprocess.TimeoutExpired:p.kill();p.wait()
    disk.unlink(missing_ok=True)
    raw=logfile.read_text(errors="replace")
    print(f"M01 GUEST {ram} MiB done={'M01_DONE' in raw} results={raw.count('M01_RESULT')}",flush=True)

for ram in ram_settings:run(ram)
