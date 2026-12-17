#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
cd "$(dirname -- "${BASH_SOURCE[0]}")/../.."
mkdir -p out/layout-objects
exec > >(tee out/layout-build.log) 2>&1
CROSS=${CROSS_COMPILE:-i486-linux-musl-}
CC=$(command -v "${CROSS}gcc")
STRIP=$(command -v "${CROSS}strip")
[[ $("$CC" -dumpmachine) == i486-*musl* ]]
mapfile -t libs < <(find out/lexbor-build -name liblexbor_static.a -type f)
[[ ${#libs[@]} == 1 ]]
flags=(-Os -march=i486 -mtune=i486 -mno-mmx -mno-sse -mno-sse2 -mfpmath=387 -ffunction-sections -fdata-sections -fno-pie -std=gnu11 -DLEXBOR_STATIC -Isrc/core -Isrc -Isrc/gfx -Iout/lexbor-src/source -include experiments/i486/offline-platform.h)
objs=()
for src in src/layout.c src/paint.c src/texture.c src/anim.c src/selection.c experiments/i486/layout-boundaries.c; do
 obj="out/layout-objects/$(basename "$src" .c).o"
 echo "compile $src"
 "$CC" "${flags[@]}" -c "$src" -o "$obj"
 objs+=("$obj")
done
"$CC" "${flags[@]}" -static -no-pie experiments/i486/layout-probe.c "${objs[@]}" out/bitmap-text.o -Wl,--start-group out/libweststar-document.a "${libs[0]}" out/libweststar-gfx.a -Wl,--end-group -lm -Wl,--gc-sections,-Map,out/layout.map -o out/layout.unstripped
"$STRIP" --strip-all -o out/layout.bin out/layout.unstripped

# W06 links the same objects, but the ns_paint call retains the real painter.
"$CC" "${flags[@]}" -static -no-pie experiments/i486/render.c "${objs[@]}" out/bitmap-text.o -Wl,--start-group out/libweststar-document.a "${libs[0]}" out/libweststar-gfx.a -Wl,--end-group -lm -Wl,--gc-sections,-Map,out/render.map -o out/render.unstripped
"$STRIP" --strip-all -o out/render.bin out/render.unstripped
