#!/usr/bin/env bash
# A small, swapless, actual i486 Linux measurement kernel.
set -Eeuo pipefail
src=$(realpath "$1")
out=$2
mkdir -p "$out"
out=$(realpath "$out")
cd "$src"
make ARCH=i386 O="$out" tinyconfig
c="$src/scripts/config"
# tinyconfig can have a surprisingly different baseline between releases.
# Use the exact symbol names and verify the resolved .config.
for symbol in 64BIT SMP HIGHMEM64G HIGHMEM4G MODULES NET SWAP BLK_DEV_INITRD DEBUG_INFO KALLSYMS; do
  "$c" --file "$out/.config" -d "$symbol"
done
# tinyconfig already selected a CPU. Kconfig choice entries are mutually
# exclusive; scripts/config -e alone can leave the old choice enabled.
# Clear all members of the pinned kernel's first (Processor family) choice.
while IFS= read -r symbol; do
  "$c" --file "$out/.config" -u "$symbol"
done < <(awk '/^choice$/{in_choice=1;next} /^endchoice$/{exit} in_choice && /^config /{print $2}' arch/x86/Kconfig.cpu)
for symbol in M486 MMU PRINTK TTY SERIAL_8250 SERIAL_8250_CONSOLE BINFMT_ELF PROC_FS PROC_PAGE_MONITOR SYSFS SYSCTL PROC_SYSCTL DEVTMPFS DEVTMPFS_MOUNT BLOCK PCI VIRTIO VIRTIO_PCI VIRTIO_PCI_LEGACY VIRTIO_BLK EXT2_FS MULTIUSER FUTEX; do
  "$c" --file "$out/.config" -e "$symbol"
done
"$c" --file "$out/.config" --set-val SERIAL_8250_NR_UARTS 1 --set-val SERIAL_8250_RUNTIME_UARTS 1
make ARCH=i386 O="$out" olddefconfig
for symbol in X86_32 M486 PRINTK TTY SERIAL_8250 SERIAL_8250_CONSOLE BINFMT_ELF PROC_FS PROC_PAGE_MONITOR DEVTMPFS DEVTMPFS_MOUNT BLOCK PCI VIRTIO VIRTIO_PCI VIRTIO_PCI_LEGACY VIRTIO_BLK EXT2_FS; do
  grep -qx "CONFIG_${symbol}=y" "$out/.config" || {
    echo "missing kernel configuration: $symbol"
    cat "$out/.config"
    exit 1
  }
done
grep -qx 'CONFIG_X86_MINIMUM_CPU_FAMILY=4' "$out/.config"
if grep -qx 'CONFIG_SWAP=y' "$out/.config"; then
  echo "unexpected swap support"
  exit 1
fi
make -j"$(nproc)" ARCH=i386 O="$out" bzImage
