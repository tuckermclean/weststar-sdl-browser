#!/usr/bin/env bash
set -Eeuo pipefail

# Use the exact V25 filesystem and boot image as the control. A small
# top-level directory adds the candidate and fixtures to the same disc.
base_iso=$(realpath "${1:?V25 ISO}")
base_root=$(realpath "${2:?V25 rootfs.squashfs}")
candidate=$(realpath "${3:?reading-mode executable}")
output=$(realpath -m "${4:?new ISO path}")
[[ ! -e $output ]]
work=$(mktemp -d "$(dirname "$output")/.reading35.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
stage=$work/extension
mkdir -p "$stage/reading35"
install -m 755 "$candidate" "$stage/reading35/weststar"
python3 "$(dirname "$0")/fixtures.py" "$stage/reading35"
cp --reflink=auto "$base_root" "$work/rootfs.squashfs"
mksquashfs "$stage" "$work/rootfs.squashfs" -processors 3 -no-progress -no-recovery -all-root
unsquashfs -cat "$base_root" weststar/stele-weststar-tuned > "$work/v25"
unsquashfs -cat "$work/rootfs.squashfs" weststar/stele-weststar-tuned | cmp - "$work/v25"
unsquashfs -cat "$work/rootfs.squashfs" reading35/weststar | cmp - "$candidate"
xorriso -indev "$base_iso" -outdev "$output" -boot_image any replay \
    -map "$work/rootfs.squashfs" /rootfs.squashfs -commit -end
(
    cd "$(dirname "$output")"
    sha256sum "$(basename "$output")" > "$(basename "$output").sha256"
)
