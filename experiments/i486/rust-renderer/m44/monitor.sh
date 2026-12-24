#!/usr/bin/env bash
# Separate instrumented ISO. Reuse the same optical root and verified binaries.
set -euo pipefail
here=$(realpath "$(dirname "$0")")
cd out
s=$PWD/stage
for name in st htop; do
    src=mono/usr/bin/$name
    readelf -h "$src" | grep ELF32
    file "$src"
    install -m755 "$src" "$s/bin/$name"
done
mkdir -p "$s/usr/share/terminfo"
install -Dm644 mono/usr/share/terminfo/s/st-256color "$s/usr/share/terminfo/s/st-256color"
gcc -m32 -march=i486 -Os -static -nostdlib -fno-pie -no-pie -fno-stack-protector -s -o "$s/bin/mirror" "$here/monitor-vt.c"
infocmp linux > linux.ti
tic -o "$s/usr/share/terminfo" linux.ti
install -m644 "$here/htoprc" "$s/etc/htoprc"
install -m755 "$here/stats" "$s/bin/stats"
install -m755 "$here/monitor-init" "$s/sbin/init"
find "$s" -exec touch -h -d @1704067200 {} +
xorriso -as mkisofs -R -uid 0 -gid 0 -V WESTSTARSTAT --modification-date=2024010100000000 \
  -b isolinux/isolinux.bin -c isolinux/boot.cat -no-emul-boot -boot-load-size 4 \
  -boot-info-table -o weststar-stats.iso "$s"
sha256sum weststar-stats.iso kernel/bzImage cd/weststar | tee evidence/stats.sha256
