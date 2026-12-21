#!/usr/bin/env bash
set -Eeuo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
br="$(realpath "$1")"
out="$(realpath "$2")"
mkdir -p "$out"/results "$out"/buildroot
build="$out/buildroot"
make -C "$br" O="$build" BR2_EXTERNAL="$here" BR2_DEFCONFIG="$here/buildroot.defconfig" defconfig
# Preserve the resolved config even on a preflight failure. CXX is a visible
# toolchain selection; BR2_INSTALL_LIBSTDCPP is the hidden result it selects.
cp "$build/.config" "$out/results/buildroot.config"
required=(BR2_i386 BR2_x86_i486 BR2_TOOLCHAIN_BUILDROOT_MUSL
          BR2_TOOLCHAIN_BUILDROOT_CXX BR2_INSTALL_LIBSTDCPP BR2_KERNEL_HEADERS_6_12
          BR2_OPTIMIZE_S BR2_PACKAGE_BUSYBOX BR2_PACKAGE_XORG7
          BR2_PACKAGE_XSERVER_XORG_SERVER BR2_PACKAGE_XSERVER_XORG_SERVER_KDRIVE
          BR2_PACKAGE_XSERVER_XORG_SERVER_XVFB BR2_PACKAGE_XLIB_LIBXFT
          BR2_PACKAGE_DILLO BR2_PACKAGE_OPENSSL BR2_PACKAGE_DEJAVU BR2_TARGET_ROOTFS_TAR)
missing=0
for opt in "${required[@]}"; do
  if ! grep -qx "$opt=y" "$build/.config"; then
    echo "Missing Buildroot option: $opt"
    missing=1
  fi
done
if (( missing )); then
  echo "Buildroot preflight failed; full resolved configuration is in the artifact."
  exit 1
fi
echo M12_BUILDROOT_PREFLIGHT_OK
git -C "$br" rev-parse HEAD | tee "$out/results/buildroot.revision"
make -C "$br" O="$build" 2>&1 | tee "$out/buildroot-build.log" | tail -n 150
target="$build/target"
find "$target"/usr/bin -maxdepth 1 -name 'dillo*' -exec file {} \; | tee "$out/results/target-files.txt"
readelf -h "$target/usr/bin/dillo" | tee "$out/results/dillo-elf.txt"
grep -q ELF32 "$out/results/dillo-elf.txt"
grep -q 'Intel 80386' "$out/results/dillo-elf.txt"
python3 "$here/size.py" "$target" "$out/results/target-size.json" target | tee "$out/results/target-size-summary.txt"
qemu-i386 -cpu 486 -L "$target" "$target/usr/bin/dillo" --version 2>&1 | tee "$out/results/target-version.txt"
test -f "$build/images/rootfs.tar"
