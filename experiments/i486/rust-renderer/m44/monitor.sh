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
gzip -dc "$s/usr/share/fonts/terminus/ter-x16n.pcf.gz" > term.pcf
pcf2bdf term.pcf > term.bdf
python3 - <<'PY' > font.h
from pathlib import Path
import re
print('static const unsigned char font[256][16]={')
count=0
for glyph in Path('term.bdf').read_text().split('STARTCHAR ')[1:]:
    n=int(re.search(r'^ENCODING (\d+)',glyph,re.M)[1])
    if 32 <= n <= 126:
        rows=glyph.split('BITMAP')[1].split('ENDCHAR')[0].split()
        assert len(rows)==16
        print('[%d]={%s},'%(n,','.join('0x'+r for r in rows)))
        count+=1
assert count==95
print('};')
PY
gcc -I. -m32 -march=i486 -Os -static -nostdlib -fno-pie -no-pie -fno-stack-protector -s -o "$s/bin/mirror" "$here/monitor-vt.c"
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
