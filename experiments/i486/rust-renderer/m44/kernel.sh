#!/usr/bin/env bash
# Separate BIOS-only test kernel. Build from the repository root on x86-64.
set -euo pipefail
export LC_ALL=C KBUILD_BUILD_USER=weststar KBUILD_BUILD_HOST=i486 KBUILD_BUILD_VERSION=1
export KBUILD_BUILD_TIMESTAMP='2026-01-01 00:00:00 UTC'
mkdir -p out/kernel
out=$PWD/out/kernel
archive=linux-6.12.80.tar.xz
test -f "$archive" || curl --retry 3 -fLsS "https://cdn.kernel.org/pub/linux/kernel/v6.x/$archive" -o "$archive"
echo 'e1444aeb771db0f0bd885a03585577d4507b5d6adca3e7c8c522a464458ee014d94df8c63b57857c3696cb644ccaab5f7bdc094755c20bb6e710f2368ab1c42f  linux-6.12.80.tar.xz' > "$out/source.sha512"
sha512sum -c "$out/source.sha512"
tar -xf "$archive"
cd linux-6.12.80
export ARCH=i386
make -s tinyconfig
cfg=scripts/config
while read -r sym; do
  "$cfg" -u "$sym"
done < <(awk '/^choice$/{c=1;next} /^endchoice$/{exit} c && /^config /{print $2}' arch/x86/Kconfig.cpu)
for sym in 64BIT SMP HIGHMEM64G HIGHMEM4G MODULES SWAP BLK_DEV_INITRD RELOCATABLE RANDOMIZE_BASE DEBUG_INFO KALLSYMS ACPI EFI SECURITY SOUND USB_SUPPORT HID DRM NETDEVICES INET WIRELESS WLAN; do
  "$cfg" -d "$sym"
done
required=(M486 MMU PRINTK TTY SERIAL_8250 SERIAL_8250_CONSOLE BINFMT_ELF BINFMT_SCRIPT
 PROC_FS PROC_PAGE_MONITOR SYSFS SYSCTL PROC_SYSCTL DEVTMPFS DEVTMPFS_MOUNT
 BLOCK BLK_DEV PCI SCSI BLK_DEV_SR ATA ATA_SFF ATA_BMDMA ATA_PIIX PATA_LEGACY ISO9660_FS
 MULTIUSER FUTEX POSIX_TIMERS ADVISE_SYSCALLS COMPAT_32BIT_TIME
 NET UNIX SYSVIPC SHMEM TMPFS EPOLL EVENTFD TIMERFD SIGNALFD
 VT VT_CONSOLE VGA_CONSOLE FB FB_VESA FB_S3 FB_DEVICE FRAMEBUFFER_CONSOLE
 INPUT INPUT_KEYBOARD KEYBOARD_ATKBD SERIO SERIO_I8042 INPUT_EVDEV INPUT_MOUSE MOUSE_PS2 INPUT_MOUSEDEV)
for sym in "${required[@]}" PATA_OLDPIIX PATA_SIS PATA_VIA PATA_ALI ATA_GENERIC \
   PCI_DIRECT ISA ISA_BUS_API VGA_ARB VIDEO_SELECT SYSFB FB_MODE_HELPERS \
   FONT_8x16 FONT_8x8 UNIX98_PTYS DEVPTS_FS MEMBARRIER FILE_LOCKING \
   X86_VERBOSE_BOOTUP EARLY_PRINTK IKCONFIG IKCONFIG_PROC; do
  "$cfg" -e "$sym"
done
"$cfg" -d FB_S3_DDC
"$cfg" --set-val PHYSICAL_START 0x100000 --set-val PHYSICAL_ALIGN 0x100000 \
  --set-val SERIAL_8250_NR_UARTS 1 --set-val SERIAL_8250_RUNTIME_UARTS 1 \
  --set-val LOG_BUF_SHIFT 14 --set-str LOCALVERSION '-weststar16'
make -s olddefconfig
cp .config "$out/linux.config"
bad=0
for sym in "${required[@]}" X86_32 PCI_DIRECT; do
  grep -qx "CONFIG_$sym=y" .config || { echo "unresolved: $sym"; bad=1; }
done
if grep -E '^CONFIG_(SWAP|SMP|RELOCATABLE|MODULES|BLK_DEV_INITRD)=y' .config; then bad=1; fi
grep -qx CONFIG_X86_MINIMUM_CPU_FAMILY=4 .config
grep -qx CONFIG_PHYSICAL_START=0x100000 .config
grep -qx CONFIG_PHYSICAL_ALIGN=0x100000 .config
test "$bad" = 0
make -s -j"$(nproc)" bzImage
cp arch/x86/boot/bzImage "$out/"
size vmlinux | tee "$out/size.txt"
(cd "$out" && sha256sum bzImage linux.config > SHA256SUMS)
