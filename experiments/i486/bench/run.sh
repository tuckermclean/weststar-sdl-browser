#!/usr/bin/env bash
# Run from repository root, after the pinned binaries and kernel are available.
set -euo pipefail
cd "$(dirname -- "${BASH_SOURCE[0]}")/../../.."
base=out/bench
mkdir -p "$base/root"/{proc,sys,dev,tmp,fixtures} "$base/evidence"
cp out/bench-init "$base/root/bench-init"
cp out/render.bin "$base/root/weststar"
cp out/bench-input/stele "$base/root/stele"
chmod +x "$base/root/"{bench-init,weststar,stele}
python3 experiments/i486/bench/corpus.py "$base/root/fixtures"
sha256sum "$base/root/"{weststar,stele,bench-init} "$base/root/fixtures/"*.html out/bench-input/vmlinuz out/bench-input/vmlinuz-lowmem > "$base/evidence/SHA256SUMS"
printf '%s\n' 'linux-6.12.80-w07-lowmem' > "$base/evidence/kernel-profile.txt"
qemu-system-i386 --version > "$base/evidence/qemu-version.txt"
python3 experiments/i486/bench/host-smoke.py "$base/root" "$base/evidence"
xorriso -as mkisofs -R -o "$base/bench.iso" "$base/root" > "$base/evidence/iso.log" 2>&1
result=0
for spec in '486:16' 'pentium:32'; do
  cpu=${spec%:*}; ram=${spec#*:}
  for engine in weststar stele; do
    log="$base/evidence/$cpu-$ram-$engine.serial.log"
    echo "Guest $cpu $ram MiB $engine"
    set +e
    timeout --kill-after=10 180 qemu-system-i386 -machine pc,accel=tcg -cpu "$cpu" -m "$ram" -smp 1 \
      -display none -serial stdio -monitor none -nic none -no-reboot \
      -kernel out/bench-input/vmlinuz-lowmem -drive "file=$base/bench.iso,media=cdrom,format=raw,if=ide" \
      -append "root=/dev/sr0 rootfstype=iso9660 rootwait ro init=/bench-init console=ttyS0,115200n8 devtmpfs.mount=1 earlyprintk=serial,ttyS0,115200 loglevel=7 nokaslr panic=1 bench_engine=$engine" \
      > "$log" 2>&1
    rc=$?
    set -e
    printf '\nHOST_QEMU_EXIT=%d\n' "$rc" >> "$log"
    grep -E 'BENCH_(GUEST|RESULT|ERROR|DONE)|HOST_QEMU_EXIT' "$log" || true
    if ! grep -q 'BENCH_DONE ok=1' "$log"; then
      echo "Boot/benchmark incomplete: last serial lines"
      tail -n 80 "$log"
      result=1
    fi
  done
done
python3 experiments/i486/bench/summarize.py "$base/evidence" || result=1
exit "$result"
