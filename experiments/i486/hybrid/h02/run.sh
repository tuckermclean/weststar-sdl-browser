#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../../.."
d=out/h02; ev=$d/evidence
mkdir -p "$ev"
python3 experiments/i486/hybrid/h02/fixtures.py "$d/fixtures"
sha256sum "$d"/fixtures/* > "$ev/fixtures.sha256"
for name in stele-control stele-weststar;do
    file "$d/$name"
    readelf -h "$d/$name" | grep 'ELF32'
    readelf -h "$d/$name" | grep 'Intel 80386'
    if readelf -l "$d/$name" | grep -q INTERP;then exit 1;fi
    if readelf -d "$d/$name" | grep -q NEEDED;then exit 1;fi
done
stat -c '%s %n' "$d/stele-control" "$d/stele-weststar" out/hybrid/weststar-worker > "$ev/bench-sizes.txt"
sha256sum "$d/stele-control" "$d/stele-weststar" out/hybrid/weststar-worker "$d/h02-init" > "$ev/bench-binaries.sha256"
for engine in stele hybrid; do
    r="$d/root-$engine";mkdir -p "$r"/{proc,sys,dev,tmp}
    cp -a "$d/fixtures" "$r/"
    cp "$d/h02-init" "$r/init"
    if [[ $engine == stele ]];then
        cp "$d/stele-control" "$r/browser"
    else
        cp "$d/stele-weststar" "$r/browser"
        cp out/hybrid/weststar-worker "$r/"
    fi
    chmod +x "$r/init" "$r/browser"
    xorriso -as mkisofs -R -o "$d/$engine.iso" "$r" > "$ev/$engine.iso.log" 2>&1
done
for ram in 32 16 8; do
  for engine in stele hybrid; do
    log="$ev/$engine-$ram.serial.log"
    echo "H02 starting engine=$engine guest_ram_mib=$ram"
    set +e
    timeout --kill-after=10 360 qemu-system-i386 -machine pc,accel=tcg -cpu 486 -m "$ram" -smp 1 -vga std \
      -display none -serial stdio -monitor none -nic none -no-reboot -kernel "$d/vmlinuz-h02" \
      -drive "file=$d/$engine.iso,media=cdrom,format=raw,if=ide" \
      -append "root=/dev/sr0 rootfstype=iso9660 rootwait ro init=/init console=ttyS0,115200n8 devtmpfs.mount=1 earlyprintk=serial,ttyS0,115200 loglevel=4 nokaslr panic=1 vga=0x311 h02_engine=$engine" > "$log" 2>&1
    rc=$?
    set -e
    printf '\nH02_HOST_QEMU_EXIT=%d\n' "$rc" >> "$log"
    grep -E 'H02_(GUEST|TIMER_OK|BEGIN|PHASE|RESULT|DONE|INFRA|ERROR|HOST_QEMU_EXIT)|Out of memory|Killed process|Kernel panic' "$log" || true
    if ! grep -q 'H02_DONE ok=1' "$log"; then tail -n 40 "$log";fi
  done
done
python3 experiments/i486/hybrid/h02/summarize.py "$ev" | tee "$ev/summary.md"
