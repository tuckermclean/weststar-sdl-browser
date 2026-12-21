"""Run the exact M06 compact renderer and controller across physical RAM sizes."""
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

RAMS = (16, 14, 12, 10, 8)
TRIALS = ((128, 1),) + tuple((m, n) for m in RAMS for n in (1, 2))
CASES = ("wikipedia-486", "blank")
VARIANT = "weststar-compact"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(out, kernel, ram, trial):
    root = out / "rootfs"
    results = out / "results"
    label = f"{ram}m-{trial}"
    (root / "jobs").write_text("".join(f"{key} {VARIANT} 800 480\n" for key in CASES))
    disk = out / f"guest-{label}.ext2"
    disk.unlink(missing_ok=True)
    log = results / f"guest-{label}.log"
    host = dict(ram_mib=ram, trial=trial, label=label, done=False, host_timeout=False)
    start = time.monotonic()
    try:
        size = int(subprocess.check_output(["du", "-sm", str(root)]).split()[0]) + 24
        subprocess.run(["truncate", "-s", f"{size}M", str(disk)], check=True)
        subprocess.run(["mke2fs", "-q", "-F", "-t", "ext2", "-d", str(root), str(disk)], check=True)
        args = ["qemu-system-i386", "-machine", "pc,accel=tcg", "-cpu", "486", "-m", str(ram), "-smp", "1",
                "-display", "none", "-monitor", "none", "-serial", "stdio", "-nic", "none", "-no-reboot",
                "-kernel", str(kernel), "-append", "root=/dev/vda ro init=/init console=ttyS0,115200 loglevel=4 panic=5",
                "-drive", f"file={disk},format=raw,if=none,id=guestdisk,readonly=on",
                "-device", "virtio-blk-pci,drive=guestdisk,disable-modern=on"]
        with log.open("wb") as f:
            p = subprocess.Popen(args, stdout=f, stderr=subprocess.STDOUT)
            try:
                until = time.monotonic() + 180
                while p.poll() is None:
                    if b"M01_DONE" in log.read_bytes():
                        host["done"] = True
                        break
                    if time.monotonic() >= until:
                        host["host_timeout"] = True
                        break
                    time.sleep(.5)
                host["pre_stop_exit"] = p.poll()
            finally:
                if p.poll() is None:
                    p.terminate()
                    try:
                        p.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        p.kill()
                        p.wait()
            host["exit"] = p.returncode
        raw = log.read_text(errors="replace")
        host["done"] = "M01_DONE" in raw.splitlines()
    except (OSError, subprocess.CalledProcessError) as e:
        host["host_error"] = str(e)
    finally:
        disk.unlink(missing_ok=True)
        host["host_elapsed_s"] = round(time.monotonic() - start, 2)
        (results / f"host-{label}.json").write_text(json.dumps(host, indent=2))
    print(f"M07 {label} {host}", flush=True)


def main():
    out, kernel = (Path(x).resolve() for x in sys.argv[1:3])
    root, results = out / "rootfs", out / "results"
    cases = json.loads((results / "manifest.json").read_text())
    assert set(CASES) <= {m["id"] for m in cases if m["status"] == "ready"}, "real replay unavailable"
    assert (root / "binaries" / VARIANT).is_file()
    paths = [kernel, root / "init", root / "binaries" / VARIANT, results / "kernel.config", results / "kernel-source.sha256"]
    inputs = [p for c in CASES for p in (root / "corpus" / c).rglob("*") if p.is_file()]
    hashes = {str(p.relative_to(out) if p.is_relative_to(out) else p.name): sha(p) for p in paths + sorted(inputs)}
    (results / "hashes.json").write_text(json.dumps(hashes, indent=2))
    for ram, trial in TRIALS:
        run(out, kernel, ram, trial)
    # Guard against accidental mutation across the matrix.
    assert all(sha(p) == hashes[str(p.relative_to(out) if p.is_relative_to(out) else p.name)]
               for p in paths + inputs), "benchmark inputs changed during matrix"


if __name__ == "__main__":
    main()
