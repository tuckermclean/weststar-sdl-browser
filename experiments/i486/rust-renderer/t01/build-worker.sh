#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname -- "$0")/../../../.."
r=experiments/i486/rust-renderer/t01
# The R00b binary remains untouched as the control.
bash experiments/i486/rust-renderer/r00b/build-worker.sh
d=out/w07e2
mkdir -p out/t01
test -f out/t01/atlas.h
python3 "$r/patch-text.py" out/w07e/generated/bitmap-text.c out/t01/text.c
CROSS=${CROSS_COMPILE:-i486-linux-musl-}
CC=$(command -v "${CROSS}gcc")
STRIP=$(command -v "${CROSS}strip")
flags=(-Os -flto=2 -march=i486 -mtune=i486 -mno-mmx -mno-sse -mno-sse2 -mfpmath=387 -ffunction-sections -fdata-sections -fno-pie -std=gnu11 -DLEXBOR_STATIC)
inc=(-I"$d/src/core" -I"$d/src" -I"$d/src/gfx" -Iout/lexbor-src/source -Iexperiments/i486 -Iout/t01 -include experiments/i486/offline-platform.h)
mapfile -t lex < <(find out/w07e/lexbor-lto -name liblexbor_static.a -type f)
[[ ${#lex[@]} == 1 ]]
objs=("$d/both/layout.o")
for n in paint texture anim selection;do objs+=("$d/compact/$n.o");done
"$CC" "${flags[@]}" "${inc[@]}" -c out/t01/text.c -o out/t01/text.o
"$CC" "${flags[@]}" "${inc[@]}" -static -no-pie out/r00b/worker.c out/r00b/boundaries.c experiments/i486/rust-renderer/r00b/cache.c "${objs[@]}" out/t01/text.o -Wl,--start-group "$d/both-doc.a" "${lex[0]}" out/w07e/lto-glyph-gfx.a -Wl,--end-group -lm -Wl,--gc-sections,-Map,out/t01/worker.map -o out/t01/worker.unstripped
"$STRIP" --strip-all -o out/t01/weststar-worker out/t01/worker.unstripped
"$CC" "${flags[@]}" "${inc[@]}" -DT01_PAINT_PROBE -static -no-pie "$r/probe.c" out/t01/text.o out/w07e/lto-glyph-gfx.a -lm -Wl,--gc-sections -o out/t01/probe
