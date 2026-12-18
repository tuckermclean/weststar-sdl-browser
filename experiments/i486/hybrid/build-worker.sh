#!/usr/bin/env bash
# Link a new H01 adapter against exactly the W07e2 optimized object configuration.
set -euo pipefail
cd "$(dirname -- "$0")/../../.."
bash experiments/i486/build.sh
bash experiments/i486/build-document.sh
bash experiments/i486/build-bitmap.sh
bash experiments/i486/build-layout.sh
bash experiments/i486/bench/build-variants.sh
bash experiments/i486/bench/build-round2.sh
d=out/w07e2
CROSS=${CROSS_COMPILE:-i486-linux-musl-}
CC=$(command -v "${CROSS}gcc")
STRIP=$(command -v "${CROSS}strip")
NM=$(command -v "${CROSS}nm")
flags=(-Os -flto=2 -march=i486 -mtune=i486 -mno-mmx -mno-sse -mno-sse2 -mfpmath=387 -ffunction-sections -fdata-sections -fno-pie -std=gnu11 -DLEXBOR_STATIC)
inc=(-I"$d/src/core" -I"$d/src" -I"$d/src/gfx" -Iout/lexbor-src/source -include experiments/i486/offline-platform.h)
mapfile -t lex < <(find out/w07e/lexbor-lto -name liblexbor_static.a -type f)
[[ ${#lex[@]} == 1 ]]
objs=("$d/both/layout.o")
for n in paint texture anim selection layout-boundaries;do objs+=("$d/compact/$n.o");done
mkdir -p out/hybrid
"$CC" "${flags[@]}" "${inc[@]}" -static -no-pie experiments/i486/hybrid/worker.c "${objs[@]}" "$d/compact/bitmap-glyph.o" -Wl,--start-group "$d/both-doc.a" "${lex[0]}" out/w07e/lto-glyph-gfx.a -Wl,--end-group -lm -Wl,--gc-sections,-Map,out/hybrid/worker.map -o out/hybrid/worker.unstripped
"$STRIP" --strip-all -o out/hybrid/weststar-worker "$PWD/out/hybrid/worker.unstripped"
"$NM" -n -S out/hybrid/worker.unstripped > out/hybrid/worker.symbols
