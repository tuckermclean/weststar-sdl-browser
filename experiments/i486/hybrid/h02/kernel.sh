#!/usr/bin/env bash
# Build only a small diagnostic bzImage; never alter the Monolith release.
set -euo pipefail
cd "$(dirname -- "${BASH_SOURCE[0]}")/../../../.."
root=$PWD
base=$root/out/h02
ev=$base/evidence
mkdir -p "$ev"
tarball=$base/linux-6.12.80.tar.xz
echo 'e1444aeb771db0f0bd885a03585577d4507b5d6adca3e7c8c522a464458ee014d94df8c63b57857c3696cb644ccaab5f7bdc094755c20bb6e710f2368ab1c42f  '"$tarball" | sha512sum -c -
src=$base/linux-6.12.80
if [[ ! -d "$src" ]]; then tar -xJf "$tarball" -C "$base"; fi
cd "$src"
CROSS=${CROSS_COMPILE:-i486-linux-musl-}
[[ $("${CROSS}gcc" -dumpmachine) == i486-*musl* ]]
export KBUILD_BUILD_TIMESTAMP='2026-01-01 00:00:00 UTC'
export KBUILD_BUILD_USER=benchmark KBUILD_BUILD_HOST=h02 KBUILD_BUILD_VERSION=1
make ARCH=i386 CROSS_COMPILE="$CROSS" KCONFIG_ALLCONFIG="$root/experiments/i486/hybrid/h02/kernel.config" allnoconfig
make ARCH=i386 CROSS_COMPILE="$CROSS" olddefconfig
cp .config "$ev/h02.resolved.config"
# Do not boot a silent misconfiguration.
for key in M486 X86_32 PCI SCSI BLK_DEV_SR ATA ATA_SFF ATA_BMDMA ATA_PIIX ISO9660_FS PROC_FS TMPFS SHMEM DEVTMPFS DEVTMPFS_MOUNT TTY SERIAL_8250 SERIAL_8250_CONSOLE BINFMT_ELF FUTEX POSIX_TIMERS COMPAT_32BIT_TIME MULTIUSER SYSFS FB FB_DEVICE FB_VESA PROC_CHILDREN; do
  grep -qx "CONFIG_$key=y" .config || { echo "missing kernel option $key"; exit 1; }
done
grep -qx 'CONFIG_PHYSICAL_START=0x200000' .config
grep -qx 'CONFIG_PHYSICAL_ALIGN=0x200000' .config
grep -qx '# CONFIG_RELOCATABLE is not set' .config
grep -qx '# CONFIG_SWAP is not set' .config
make -j2 ARCH=i386 CROSS_COMPILE="$CROSS" bzImage 2>&1 | tee "$ev/h02-kernel-build.log"
cp arch/x86/boot/bzImage "$base/vmlinuz-h02"
sha256sum "$base/vmlinuz-h02" "$ev/h02.resolved.config" > "$ev/h02-kernel-sha256.txt"
stat -c '%s %n' "$base/vmlinuz-h02"
