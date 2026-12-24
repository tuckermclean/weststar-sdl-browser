#!/usr/bin/env bash
# Run at repository root. out/kernel, out/cd and out/inputs contain pinned dependencies.
set -euo pipefail
export LC_ALL=C TZ=UTC
here=$(realpath "$(dirname "$0")")
base=$here/../m43
cd out
mkdir -p evidence
(cd kernel && sha256sum -c SHA256SUMS)
(cd cd && sha256sum -c "$base/evidence/files.sha256")
(cd inputs && sha256sum -c "$base/inputs.sha256")
mkdir stage
s=$PWD/stage
mkdir -p "$s"/{boot,bin,sbin,dev,proc,sys,tmp,etc,usr/share/fonts,isolinux,bounds42,weststar}
xorriso -osirrox on -indev inputs/monolith.iso \
  -extract /boot/vmlinuz stock.bzImage -extract /boot/initrd.img stock.initrd \
  -extract /isolinux/isolinux.bin "$s/isolinux/isolinux.bin" \
  -extract /isolinux/ldlinux.c32 "$s/isolinux/ldlinux.c32" \
  -extract /rootfs.squashfs base.sqfs
python3 - <<'PY' | tee evidence/headers.txt
from pathlib import Path
import struct
for name in ('stock.bzImage','kernel/bzImage'):
    b=Path(name).read_bytes()
    assert b[0x202:0x206]==b'HdrS'
    pref,init=struct.unpack_from('<QI',b,0x258)
    print(f'{name}: file={len(b)} relocatable={b[0x234]} pref_address={pref:#x} init_size={init:#x} end={pref+init:#x}')
    if name.startswith('kernel'):
        assert pref==1048576 and b[0x234]==0 and pref+init < 16*1048576
print('stock initrd bytes:',Path('stock.initrd').stat().st_size)
PY
unsquashfs -no-progress -d mono base.sqfs
find mono -type f \( -name htop -o -name st -o -name st-256color -o -name xterm -o -name "libncurses*.so*" \) -exec file {} \; | tee evidence/terminals.txt
cp mono/usr/share/fonts/terminus/fonts.dir evidence/fonts.txt
for name in busybox Xfbdev; do
    src=$(find mono -type f -name "$name" -print -quit)
    echo "$name from $src"
    test -n "$src"
    file "$src"
    if readelf -l "$src" | grep INTERP; then exit 1; fi
    install -m755 "$src" "$s/bin/$name"
done
for cmd in sh mount mkdir uname cat head grep; do ln -s busybox "$s/bin/$cmd"; done
cp -rL mono/usr/share/fonts/terminus "$s/usr/share/fonts/"
ln -s tmp "$s/var"
ln -s tmp/run "$s/run"
echo 'root:x:0:0:root:/tmp:/bin/sh' > "$s/etc/passwd"
echo 'root:x:0:' > "$s/etc/group"
install -m755 "$here/init" "$s/sbin/init"
install -m755 cd/weststar "$s/bounds42/weststar"
install -m644 kernel/bzImage "$s/boot/linux"
(cd "$s/weststar" && debugfs -R 'rdump /corpus .' ../../inputs/guest.ext2 && sha256sum -c "$base/replay.sha256" >/dev/null)
find "$s/weststar/corpus" -type d -exec chmod 755 {} +
find "$s/weststar/corpus" -type f -exec chmod 644 {} +
cat > "$s/isolinux/isolinux.cfg" <<'EOF'
DEFAULT weststar
PROMPT 0
TIMEOUT 10
LABEL weststar
  KERNEL /boot/linux
  APPEND root=/dev/sr0 rootfstype=iso9660 ro rootwait vga=788 video=s3fb:800x600-16@60 console=tty0 console=ttyS0,115200n8 panic=0 pata_legacy.all=1
LABEL s3
  KERNEL /boot/linux
  APPEND root=/dev/sr0 rootfstype=iso9660 ro rootwait vga=normal video=s3fb:800x600-16@60 console=tty0 console=ttyS0,115200n8 panic=0 pata_legacy.all=1
EOF
du -sh "$s"/*
find "$s" -exec touch -h -d @1704067200 {} +
xorriso -as mkisofs -R -uid 0 -gid 0 -V WESTSTAR16 --modification-date=2024010100000000 \
  -b isolinux/isolinux.bin -c isolinux/boot.cat -no-emul-boot -boot-load-size 4 \
  -boot-info-table -o weststar-16m.iso "$s"
xorriso -osirrox on -indev weststar-16m.iso -extract /bounds42/weststar check.bin \
  -extract /boot/linux check.kernel -extract /weststar/corpus check/corpus
cmp check.bin cd/weststar
cmp check.kernel kernel/bzImage
(cd check && sha256sum -c "$base/replay.sha256" >/dev/null)
sha256sum weststar-16m.iso kernel/bzImage cd/weststar | tee evidence/payload.sha256
