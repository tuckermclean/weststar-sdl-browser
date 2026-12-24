#!/usr/bin/env bash
# Separate instrumented ISO. Reuse the same optical root and verified binaries.
set -euo pipefail
here=$(realpath "$(dirname "$0")")
cd out
s=$PWD/stage
for name in st htop; do
    src=$(find mono -type f -name "$name" -print -quit)
    file "$src"
    install -m755 "$src" "$s/bin/$name"
done
mkdir -p "$s/usr/share/terminfo"
infocmp xterm-256color > xterm.src
tic -o "$s/usr/share/terminfo" xterm.src
install -m644 "$here/htoprc" "$s/etc/htoprc"
install -m755 "$here/stats" "$s/bin/stats"
install -m755 "$here/monitor-init" "$s/sbin/init"
find "$s" -exec touch -h -d @1704067200 {} +
xorriso -as mkisofs -R -uid 0 -gid 0 -V WESTSTARSTAT --modification-date=2024010100000000 \
  -b isolinux/isolinux.bin -c isolinux/boot.cat -no-emul-boot -boot-load-size 4 \
  -boot-info-table -o weststar-stats.iso "$s"
sha256sum weststar-stats.iso kernel/bzImage cd/weststar | tee evidence/stats.sha256
