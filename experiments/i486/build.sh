#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
cd "$(dirname -- "${BASH_SOURCE[0]}")/../.."
mkdir -p out/gfx
exec > >(tee out/build.log) 2>&1
CROSS=${CROSS_COMPILE:-i486-linux-musl-}
CC=$(command -v "${CROSS}gcc")
AR=$(command -v "${CROSS}ar")
STRIP=$(command -v "${CROSS}strip")
[[ $("$CC" -dumpmachine) == i486-*musl* ]]
"$CC" --version
flags=(-Os -march=i486 -mtune=i486 -mno-mmx -mno-sse -mno-sse2 -mfpmath=387 -ffunction-sections -fdata-sections -fno-pie)
# Keep original rasterizer intact; omit only PNG serialization in probe copy.
python3 - <<'PY'
from pathlib import Path
s=Path('src/gfx/gfx-surface.c').read_text()
marker='/* ---- PNG '
assert s.count(marker)==1 and s.count('#include <zlib.h>')==1
Path('out/gfx/gfx-surface.c').write_text(s.split(marker)[0].replace('#include <zlib.h>\n',''))
PY
objs=()
for src in gfx-composite gfx-context gfx-matrix gfx-path gfx-pattern gfx-raster gfx-region gfx-stroke gfx-surface; do
 f=src/gfx/$src.c; [[ $src != gfx-surface ]] || f=out/gfx/gfx-surface.c
 "$CC" "${flags[@]}" -std=gnu11 -Isrc/gfx -c "$f" -o "out/gfx/$src.o"
 objs+=("out/gfx/$src.o")
done
"$AR" rcs out/libweststar-gfx.a "${objs[@]}"
"$CC" "${flags[@]}" -std=gnu11 -DGFX=1 -DHTML=0 -Isrc/gfx -static -no-pie experiments/i486/probe.c out/libweststar-gfx.a -lm -Wl,--gc-sections,-Map,out/gfx.map -o out/gfx.unstripped
"$STRIP" --strip-all -o out/gfx.bin out/gfx.unstripped
# Pinned HTML parser from Weststar's lexbor.wrap
LEX=a3ef34984689fe514716ccc561234a5a8266db4d
git init -q out/lexbor-src
git -C out/lexbor-src fetch --depth=1 https://github.com/lexbor/lexbor.git "$LEX"
git -C out/lexbor-src checkout -q --detach FETCH_HEAD
[[ $(git -C out/lexbor-src rev-parse HEAD) == "$LEX" ]]
cmake -S out/lexbor-src -B out/lexbor-build -DCMAKE_SYSTEM_NAME=Linux -DCMAKE_SYSTEM_PROCESSOR=i486 -DCMAKE_C_COMPILER="$CC" -DCMAKE_AR="$AR" -DCMAKE_BUILD_TYPE=MinSizeRel -DCMAKE_C_FLAGS="${flags[*]}" -DCMAKE_C_FLAGS_MINSIZEREL=-Os -DLEXBOR_BUILD_STATIC=ON -DLEXBOR_BUILD_SHARED=OFF -DLEXBOR_BUILD_TESTS=OFF -DLEXBOR_BUILD_EXAMPLES=OFF -DLEXBOR_BUILD_UTILS=OFF -DLEXBOR_WITH_PERF=OFF -DLEXBOR_WITHOUT_THREADS=ON
cmake --build out/lexbor-build --target lexbor_static --parallel 2
mapfile -t libs < <(find out/lexbor-build -name liblexbor_static.a -type f)
[[ ${#libs[@]} == 1 ]]
for name in html combined; do
 gfx=0; extra=(); if [[ $name == combined ]]; then gfx=1;extra=(out/libweststar-gfx.a);fi
 "$CC" "${flags[@]}" -std=gnu11 -DGFX=$gfx -DHTML=1 -DLEXBOR_STATIC -Isrc/gfx -Iout/lexbor-src/source -static -no-pie experiments/i486/probe.c "${libs[0]}" "${extra[@]}" -lm -Wl,--gc-sections,-Map,out/$name.map -o out/$name.unstripped
 "$STRIP" --strip-all -o out/$name.bin out/$name.unstripped
done
