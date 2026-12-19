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
# tinyconfig turns off visible parent menus and some ordinary Linux
# syscalls. Restore the disk menu, the monitor's alarm() watchdog and
# allocator madvise()/fadvise(), as well as legacy 32-bit time syscalls.
required=(M486 MMU PRINTK TTY SERIAL_8250 SERIAL_8250_CONSOLE BINFMT_ELF
          PROC_FS PROC_PAGE_MONITOR SYSFS SYSCTL PROC_SYSCTL DEVTMPFS
          DEVTMPFS_MOUNT BLOCK BLK_DEV PCI VIRTIO_MENU VIRTIO_PCI
          VIRTIO_PCI_LEGACY VIRTIO_BLK EXT2_FS MULTIUSER FUTEX
          POSIX_TIMERS ADVISE_SYSCALLS COMPAT_32BIT_TIME)
for symbol in "${required[@]}"; do
  "$c" --file "$out/.config" -e "$symbol"
done
"$c" --file "$out/.config" --set-val SERIAL_8250_NR_UARTS 1 --set-val SERIAL_8250_RUNTIME_UARTS 1
# The default nonrelocatable Linux load address is 16 MiB, which is
# outside an 8/16 MiB guest. Use the classic 1 MiB x86 protected-mode
# load address and matching alignment for every RAM setting.
"$c" --file "$out/.config" --set-val PHYSICAL_START 0x100000 --set-val PHYSICAL_ALIGN 0x100000
make ARCH=i386 O="$out" olddefconfig
# Report every unsatisfied symbol at once; VIRTIO itself is selected by PCI.
missing=0
for symbol in X86_32 PCI_DIRECT VIRTIO "${required[@]}"; do
  if ! grep -qx "CONFIG_${symbol}=y" "$out/.config"; then
    echo "missing kernel configuration: $symbol"
    missing=1
  fi
done
if (( missing )); then
  cat "$out/.config"
  exit 1
fi
grep -qx 'CONFIG_X86_MINIMUM_CPU_FAMILY=4' "$out/.config"
grep -qx 'CONFIG_PHYSICAL_START=0x100000' "$out/.config"
grep -qx 'CONFIG_PHYSICAL_ALIGN=0x100000' "$out/.config"
if grep -qx 'CONFIG_SWAP=y' "$out/.config"; then
  echo "unexpected swap support"
  exit 1
fi
make -j"$(nproc)" ARCH=i386 O="$out" bzImage
