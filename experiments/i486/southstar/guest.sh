#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
d=out/s01; ev=$d/evidence; mkdir -p "$ev"
python3 experiments/i486/hybrid/h02/fixtures.py "$d/fixtures"
sha256sum "$d"/fixtures/* > "$ev/fixtures.sha256"
for mode in parser cascade;do
  bin="$d/native/s01-$mode"
  [[ -x "$bin" ]] || continue
  r="$d/root-$mode";mkdir -p "$r"/{proc,sys,dev,tmp}
  cp -a "$d/fixtures" "$r/";cp "$bin" "$r/browser";cp "$d/s01-init" "$r/init"
  xorriso -as mkisofs -R -o "$d/$mode.iso" "$r" > "$ev/$mode.iso.log" 2>&1
  for ram in 32 16 8; do
    log="$ev/$mode-$ram.serial.log"
    echo "S01 starting probe=$mode guest_ram_mib=$ram"
    set +e
    timeout --kill-after=10 300 qemu-system-i386 -machine pc,accel=tcg -cpu 486 -m "$ram" -smp 1 -vga std \
      -display none -serial stdio -monitor none -nic none -no-reboot -kernel out/h02/vmlinuz-h02 \
      -drive "file=$d/$mode.iso,media=cdrom,format=raw,if=ide" \
      -append "root=/dev/sr0 rootfstype=iso9660 rootwait ro init=/init console=ttyS0,115200n8 devtmpfs.mount=1 earlyprintk=serial,ttyS0,115200 loglevel=4 nokaslr panic=1 vga=0x311 s01_engine=$mode" > "$log" 2>&1
    rc=$?
    set -e
    printf '\nS01_HOST_QEMU_EXIT=%d\n' "$rc" >> "$log"
    grep -E 'S01_(GUEST|TIMER_OK|BEGIN|STAGE|RESULT|DONE|INFRA|ERROR|HOST_QEMU_EXIT)|Out of memory|Killed process|Kernel panic' "$log" || true
  done
done
python3 experiments/i486/southstar/summarize.py "$ev" | tee "$ev/summary.md"
