#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname -- "$0")/../../../.."
r=experiments/i486/rust-renderer/c02a
bash experiments/i486/rust-renderer/t01/build-worker.sh
d=out/w07e2
o=out/c02a
mkdir -p "$o/binaries"
cp out/t01/weststar-worker "$o/binaries/weststar"
cp out/t01/worker.map "$o/baseline.map"
python3 "$r/patch.py" layout "$d/layout-both.c" "$o/layout.c"
python3 "$r/patch.py" text out/t01/text.c "$o/text.c"
python3 "$r/patch.py" texture "$d/src/texture.c" "$o/texture.c"
python3 "$r/patch.py" paint "$d/src/paint.c" "$o/paint.c"
CROSS=${CROSS_COMPILE:-i486-linux-musl-}
CC=$(command -v "${CROSS}gcc")
STRIP=$(command -v "${CROSS}strip")
flags=(-Os -flto=2 -march=i486 -mtune=i486 -mno-mmx -mno-sse -mno-sse2 -mfpmath=387 -ffunction-sections -fdata-sections -fno-pie -std=gnu11 -DLEXBOR_STATIC)
inc=(-I"$d/src/core" -I"$d/src" -I"$d/src/gfx" -Iout/lexbor-src/source -Iexperiments/i486 -Iout/t01 -include experiments/i486/offline-platform.h)
mapfile -t lex < <(find out/w07e/lexbor-lto -name liblexbor_static.a -type f)
[[ ${#lex[@]} == 1 ]]
for n in layout text paint texture; do
  "$CC" "${flags[@]}" "${inc[@]}" -c "$o/$n.c" -o "$o/$n.o"
done
link() {
  local name=$1;shift
  "$CC" "${flags[@]}" "${inc[@]}" -static -no-pie out/r00b/worker.c out/r00b/boundaries.c "$@" "$o/layout.o" "$o/text.o" "$d/compact/anim.o" "$d/compact/selection.o" -Wl,--start-group "$d/both-doc.a" "${lex[0]}" out/w07e/lto-glyph-gfx.a -Wl,--end-group -lm -Wl,--gc-sections,-Map,"$o/$name.map" -o "$o/$name.unstripped"
  "$STRIP" --strip-all -o "$o/binaries/$name" "$o/$name.unstripped"
}
link weststar-fixes experiments/i486/rust-renderer/r00b/cache.c "$d/compact/paint.o" "$d/compact/texture.o"
link weststar-cache "$r/cache.c" "$o/paint.o" "$o/texture.o"
for variant in old fixed; do
  obj=out/t01/text.o
  [[ "$variant" != fixed ]] || obj="$o/text.o"
  "$CC" "${flags[@]}" "${inc[@]}" -static -no-pie "$r/probe.c" "$obj" out/w07e/lto-glyph-gfx.a -lm -Wl,--gc-sections -o "$o/binaries/probe-$variant"
done
