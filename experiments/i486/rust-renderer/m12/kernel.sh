#!/usr/bin/env bash
# Same minimum CPU family as M11, with sockets and shared-memory syscalls to host X.
set -Eeuo pipefail
src=$(realpath "$1"); mkdir -p "$2"; out=$(realpath "$2")
cd "$src"
make ARCH=i386 O="$out" tinyconfig
c="$src/scripts/config"
for symbol in 64BIT SMP HIGHMEM64G HIGHMEM4G MODULES SWAP BLK_DEV_INITRD DEBUG_INFO KALLSYMS; do
  "$c" --file "$out/.config" -d "$symbol"
done
while IFS= read -r symbol; do
  "$c" --file "$out/.config" -u "$symbol"
done < <(awk '/^choice$/{in_choice=1;next} /^endchoice$/{exit} in_choice && /^config /{print $2}' arch/x86/Kconfig.cpu)
required=(M486 MMU PRINTK TTY SERIAL_8250 SERIAL_8250_CONSOLE BINFMT_ELF
 PROC_FS PROC_PAGE_MONITOR SYSFS SYSCTL PROC_SYSCTL DEVTMPFS DEVTMPFS_MOUNT
 BLOCK BLK_DEV PCI VIRTIO_MENU VIRTIO_PCI VIRTIO_PCI_LEGACY VIRTIO_BLK EXT2_FS
 MULTIUSER FUTEX POSIX_TIMERS ADVISE_SYSCALLS COMPAT_32BIT_TIME
 NET UNIX INET SYSVIPC SHMEM TMPFS EPOLL EVENTFD TIMERFD SIGNALFD
 SCSI BLK_DEV_SD ATA ATA_SFF ATA_BMDMA ATA_PIIX)
for symbol in "${required[@]}"; do "$c" --file "$out/.config" -e "$symbol"; done
"$c" --file "$out/.config" --set-val SERIAL_8250_NR_UARTS 1 --set-val SERIAL_8250_RUNTIME_UARTS 1
"$c" --file "$out/.config" --set-val PHYSICAL_START 0x100000 --set-val PHYSICAL_ALIGN 0x100000
make ARCH=i386 O="$out" olddefconfig
for symbol in X86_32 "${required[@]}"; do
  grep -qx "CONFIG_${symbol}=y" "$out/.config" || { echo "missing $symbol"; exit 1; }
done
grep -qx CONFIG_X86_MINIMUM_CPU_FAMILY=4 "$out/.config"
make -j"$(nproc)" ARCH=i386 O="$out" bzImage
