#!/usr/bin/env bash
# Rebuild the exact M12 kernel config except for the missing shebang handler.
set -Eeuo pipefail
src="$(realpath "$1")"
mkdir -p "$2"
out="$(realpath "$2")"
original="$(realpath "$3")"
cp "$original" "$out/.config"
"$src/scripts/config" --file "$out/.config" -e BINFMT_SCRIPT
make -C "$src" ARCH=i386 O="$out" olddefconfig
for symbol in X86_32 M486 BINFMT_ELF BINFMT_SCRIPT VIRTIO_BLK EXT2_FS UNIX INET SYSVIPC TMPFS FUTEX; do
  grep -qx "CONFIG_${symbol}=y" "$out/.config" || { echo "missing kernel config $symbol"; exit 1; }
done
grep -qx 'CONFIG_X86_MINIMUM_CPU_FAMILY=4' "$out/.config"
grep -qx 'CONFIG_PHYSICAL_START=0x100000' "$out/.config"
if grep -qx 'CONFIG_SWAP=y' "$out/.config"; then exit 1; fi
"$src/scripts/diffconfig" "$original" "$out/.config" | tee "$out/config.diff"
make -j"$(nproc)" -C "$src" ARCH=i386 O="$out" bzImage
