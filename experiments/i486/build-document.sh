#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
cd "$(dirname -- "${BASH_SOURCE[0]}")/../.."
mkdir -p out/document-objects
exec > >(tee out/document-build.log) 2>&1
CROSS=${CROSS_COMPILE:-i486-linux-musl-}
CC=$(command -v "${CROSS}gcc")
STRIP=$(command -v "${CROSS}strip")
AR=$(command -v "${CROSS}ar")
[[ $("$CC" -dumpmachine) == i486-*musl* ]]
mapfile -t libs < <(find out/lexbor-build -name liblexbor_static.a -type f)
[[ ${#libs[@]} == 1 ]]
flags=(-Os -march=i486 -mtune=i486 -mno-mmx -mno-sse -mno-sse2 -mfpmath=387 -ffunction-sections -fdata-sections -fno-pie -std=gnu11 -DLEXBOR_STATIC)
includes=(-Isrc/core -Isrc -Isrc/gfx -Iout/lexbor-src/source -include experiments/i486/offline-platform.h)
core=(ns-array ns-base64 ns-checksum ns-error ns-file ns-hash ns-keyfile ns-list ns-log ns-markup ns-mem ns-path ns-strfuncs ns-string ns-uri ns-unicode)
srcs=(src/dom.c src/html_lexbor.c src/html.c src/xml.c src/datetime.c src/css.c src/css_calc.c src/css_media.c src/css_prop_syntax.c src/css_syntax.c experiments/i486/offline-boundaries.c)
for name in "${core[@]}"; do srcs+=("src/core/$name.c"); done
objs=()
for src in "${srcs[@]}"; do
  obj="out/document-objects/$(basename "$src" .c).o"
  echo "compile $src"
  "$CC" "${flags[@]}" "${includes[@]}" -c "$src" -o "$obj"
  objs+=("$obj")
done
"$AR" rcs out/libweststar-document.a "${objs[@]}"
for n in dom cascade; do
  css=0; [[ $n != cascade ]] || css=1
  echo "link $n"
  "$CC" "${flags[@]}" "${includes[@]}" -DTEST_CSS=$css -static -no-pie experiments/i486/document-probe.c out/libweststar-document.a "${libs[0]}" -lm -Wl,--gc-sections,-Map,out/$n.map -o out/$n.unstripped
  "$STRIP" --strip-all -o out/$n.bin out/$n.unstripped
done
