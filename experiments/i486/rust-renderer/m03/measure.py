"""Guest RSS: ordinary stock/optimized binaries plus separately instrumented twins."""
import json,subprocess,sys,time
from pathlib import Path
out=Path(sys.argv[1]).resolve()
kernel=Path(sys.argv[2]).resolve()
root=out/"rootfs";results=out/"results"
cases=json.loads((results/"manifest.json").read_text())
variants=("weststar-cache","weststar-stage","weststar-vector","weststar-vector-stage")
def run(ram,jobs,seconds):
    (root/"jobs").write_text("".join(f"{key} {variant} 800 480\n" for key,variant in jobs))
    disk=out/f"guest-{ram}.ext2";disk.unlink(missing_ok=True)
    size=int(subprocess.check_output(["du","-sm",str(root)]).split()[0])+24
    subprocess.run(["truncate","-s",f"{size}M",str(disk)],check=True)
    subprocess.run(["mke2fs","-q","-F","-t","ext2","-d",str(root),str(disk)],check=True)
    args=["qemu-system-i386","-machine","pc,accel=tcg","-cpu","486","-m",str(ram),"-smp","1",
          "-display","none","-monitor","none","-serial","stdio","-nic","none","-no-reboot",
          "-kernel",str(kernel),"-append","root=/dev/vda ro init=/init console=ttyS0,115200 loglevel=4 panic=5",
          "-drive",f"file={disk},format=raw,if=none,id=guestdisk,readonly=on",
          "-device","virtio-blk-pci,drive=guestdisk,disable-modern=on"]
    log=results/f"guest-{ram}.log"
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
    print(f"M03 GUEST {ram} MiB done={'M01_DONE' in raw} results={raw.count('M01_RESULT')}",flush=True)
ready=[m["id"] for m in cases if m["status"]=="ready"]
run(128,[(c,v) for c in ready for v in variants],600)
# Genuine RAM constraint. Treat failure here as evidence, not a correctness failure.
# Test blank first and Wikipedia last so memory pressure does not hide other results.
if "wikipedia-486" in ready:
    run(16,[(c,v) for c in ("blank","wikipedia-486") if c in ready
            for v in ("weststar-cache","weststar-vector")],300)
