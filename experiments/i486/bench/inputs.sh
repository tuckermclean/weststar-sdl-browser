#!/usr/bin/env bash
# Pinned published binary and released Monolith kernel; no floating downloads.
set -euo pipefail
cd "$(dirname -- "${BASH_SOURCE[0]}")/../../.."
mkdir -p out/bench-input
base=out/bench-input
if [[ ! -f "$base/stele" ]]; then
  : "${STELE_BENCH_TOKEN:=${GH_TOKEN:-}}"
  if [[ -z "$STELE_BENCH_TOKEN" ]]; then echo "Need a token with read access to Stele Actions, or provide $base/stele" >&2; exit 2; fi
  curl --fail --silent --show-error --location --retry 2 \
    -H "Authorization: Bearer $STELE_BENCH_TOKEN" -H 'Accept: application/vnd.github+json' \
    https://api.github.com/repos/tuckermclean/stele-browser/actions/artifacts/16121450620/zip -o "$base/stele.zip"
  echo '66d65beb5a19cb4d0f5301c36551bf7fc0a36b698f1fd6034c4a135c493c14f2  out/bench-input/stele.zip' | sha256sum -c -
  unzip -p "$base/stele.zip" stele > "$base/stele"
fi
test "$(stat -c %s "$base/stele")" = 1492912
chmod +x "$base/stele"
if [[ ! -f "$base/vmlinuz" ]]; then
  curl --fail --silent --show-error --location --retry 2 \
    https://github.com/tuckermclean/themonolith/releases/download/v0.2.0-alpha2/themonolith-0.2.0-alpha2.iso -o "$base/monolith.iso"
  echo 'e419694ea704dac9401ef7ed6ab9c31b082ffa52be5695fbe9a111ec57890f20  out/bench-input/monolith.iso' | sha256sum -c -
  xorriso -osirrox on -indev "$base/monolith.iso" -extract /boot/vmlinuz "$base/vmlinuz"
fi
sha256sum "$base/stele" "$base/vmlinuz" out/render.bin
