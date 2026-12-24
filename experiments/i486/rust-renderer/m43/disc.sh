#!/usr/bin/env bash
# Build from an unmodified Monolith release. The only candidate is the tested artifact.
set -euo pipefail
export LC_ALL=C TZ=UTC
unset XORRISO_RC
unset SOURCE_DATE_EPOCH
umask 022
here=$(cd "$(dirname "$0")" && pwd)
cd_dir=$(realpath "${1:?CD artifact directory}")
inputs=$(realpath "${2:?directory containing monolith.iso and guest.ext2}")
iso=$(realpath -m "${3:?output ISO}")
[[ ! -e "$iso" ]] || { echo "Refusing to overwrite $iso" >&2; exit 1; }
work=$(mktemp -d "$(dirname "$iso")/.disc.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
(cd "$cd_dir" && sha256sum --strict -c SHA256SUMS)
(cd "$inputs" && head -1 "$here/inputs.sha256" | sha256sum --strict -c -)
# Host xorriso distributions can report the same upstream version yet
# write different ISO metadata. Select the exact inspected binaries here.
"$here/disc-tools.sh" "$inputs/packages"
export PATH="$inputs/packages/tools/usr/bin:$PATH:/usr/sbin:/sbin"
export LD_LIBRARY_PATH="$inputs/packages/tools/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
root=$work/rootfs.squashfs
stage=$work/stage
mkdir -p "$stage"/{bounds42,weststar,reading35,conformance}
# Extract just the static pages. Check the input image before using debugfs.
if [[ -e "$inputs/replay.tar.gz" ]]; then
    (cd "$inputs" && sha256sum --strict -c "$here/archive.sha256")
    tar -C "$stage/weststar" -xzf "$inputs/replay.tar.gz"
else
    (cd "$inputs" && sha256sum --strict -c "$here/inputs.sha256")
    (cd "$stage/weststar" && debugfs -R 'rdump /corpus .' "$inputs/guest.ext2")
fi
(cd "$stage/weststar" && sha256sum --strict -c "$here/replay.sha256" >/dev/null)
find "$stage/weststar/corpus" -type d -exec chmod 755 {} +
find "$stage/weststar/corpus" -type f -exec chmod 644 {} +
install -m755 "$cd_dir/weststar" "$stage/bounds42/weststar"
install -m644 "$cd_dir/acid2.html" "$stage/conformance/acid2.html"
install -m755 "$here/start" "$stage/weststar/start"
install -m644 "$here/index.html" "$stage/weststar/index.html"
python3 "$here/../m35/fixtures.py" "$stage/reading35"
xorriso -no_rc -osirrox on -indev "$inputs/monolith.iso" \
    -extract /rootfs.squashfs "$root" -extract /isolinux/isolinux.cfg "$work/isolinux.cfg"
chmod u+w "$root" "$work/isolinux.cfg"
sed -i '/^LABEL fb800$/,/^$/s/quiet vga=788$/quiet vga=788 console=ttyS0,115200n8 console=tty0/' "$work/isolinux.cfg"
grep -q 'vga=788 console=ttyS0,115200n8 console=tty0' "$work/isolinux.cfg"
mksquashfs "$stage" "$root" -processors 2 -no-progress -no-recovery -all-root \
    -mkfs-time 1704067200 -all-time 1704067200
touch -d @1704067200 "$root" "$work/isolinux.cfg"
# Replacement nodes inherit host credentials even with fixed ISO dates.
# Normalize just these two Rock Ridge records to the guest's staging identity.
xorriso -no_rc -indev "$inputs/monolith.iso" -outdev "$work/cd.iso" -boot_image any replay -boot_image any gpt_disk_guid=volume_date_uuid \
    -volume_date uuid 2024010100000000 -volume_date all_file_dates 2024010100000000 \
    -map "$root" /rootfs.squashfs -map "$work/isolinux.cfg" /isolinux/isolinux.cfg \
    -chown 1000 /rootfs.squashfs /isolinux/isolinux.cfg -- \
    -chgrp 1000 /rootfs.squashfs /isolinux/isolinux.cfg -- \
    -chmod 0644 /rootfs.squashfs /isolinux/isolinux.cfg -- -commit -end
xorriso -no_rc -osirrox on -indev "$work/cd.iso" -extract /rootfs.squashfs "$work/check.squashfs"
unsquashfs -cat "$work/check.squashfs" bounds42/weststar | cmp - "$cd_dir/weststar"
unsquashfs -cat "$work/check.squashfs" weststar/corpus/wikipedia-486/index.html | cmp - "$stage/weststar/corpus/wikipedia-486/index.html"
unsquashfs -cat "$work/check.squashfs" conformance/acid2.html | cmp - "$cd_dir/acid2.html"
mv "$work/cd.iso" "$iso"
(cd "$(dirname "$iso")" && sha256sum "$(basename "$iso")" | tee "$(basename "$iso").sha256")
