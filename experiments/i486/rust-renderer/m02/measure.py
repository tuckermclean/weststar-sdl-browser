"""One roomy, swapless actual 486 guest for apples-to-apples diagnostics."""
import json,subprocess,sys,time
from pathlib import Path
out=Path(sys.argv[1]).resolve()
kernel=Path(sys.argv[2]).resolve()
root=out/"rootfs";results=out/"results"
cases=json.loads((results/"manifest.json").read_text())
variants=("weststar-cache","weststar-stage","weststar-profile")
(root/"jobs").write_text("".join(f'{m["id"]} {v} 800 480\n' for m in cases if m["status"]=="ready" for v in variants))
disk=out/"guest-128.ext2";disk.unlink(missing_ok=True)
size=int(subprocess.check_output(["du","-sm",str(root)]).split()[0])+24
subprocess.run(["truncate","-s",f"{size}M",str(disk)],check=True)
subprocess.run(["mke2fs","-q","-F","-t","ext2","-d",str(root),str(disk)],check=True)
args=["qemu-system-i386","-machine","pc,accel=tcg","-cpu","486","-m","128","-smp","1",
      "-display","none","-monitor","none","-serial","stdio","-nic","none","-no-reboot",
      "-kernel",str(kernel),"-append","root=/dev/vda ro init=/init console=ttyS0,115200 loglevel=4 panic=5",
      "-drive",f"file={disk},format=raw,if=none,id=guestdisk,readonly=on",
      "-device","virtio-blk-pci,drive=guestdisk,disable-modern=on"]
log=results/"guest-128.log"
try:
    with log.open("wb") as f:
        p=subprocess.Popen(args,stdout=f,stderr=subprocess.STDOUT)
        until=time.monotonic()+600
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
print(f"M02 GUEST 128 MiB done={'M01_DONE' in raw} results={raw.count('M01_RESULT')}",flush=True)
