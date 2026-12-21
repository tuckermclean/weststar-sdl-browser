#!/usr/bin/env bash
set -euo pipefail
out="$(realpath "$1")"
mkdir -p "$out"/{results,install}
cd "$out"
curl --retry 3 --max-time 180 -fsSL https://dillo-browser.org/release/3.3.0/dillo-3.3.0.tar.gz -o dillo.tar.gz
echo 'db1863261d5efbd27b090e430c88064082b891cea1edf7a14e234cca51754f60  dillo.tar.gz' | sha256sum -c
tar -xf dillo.tar.gz
cd dillo-3.3.0
export CFLAGS="-Os -g0 -ffunction-sections -fdata-sections"
export CXXFLAGS="$CFLAGS"
export LDFLAGS="-Wl,--gc-sections"
./configure --prefix="$out/install" --enable-tls --enable-png --enable-jpeg 2>&1 | tee "$out/results/configure.log"
make -j"$(nproc)" 2>&1 | tee "$out/results/build.log"
make install
while IFS= read -r -d '' f; do
  if file -b "$f" | grep -q '^ELF'; then strip --strip-all "$f"; fi
done < <(find "$out/install" -type f -print0)
"$out/install/bin/dillo" --version | tee "$out/results/version.txt"
