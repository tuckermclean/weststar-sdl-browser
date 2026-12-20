#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname -- "$0")/../../../.."
r=experiments/i486/rust-renderer/m04b
prev=experiments/i486/rust-renderer/m04
m03=experiments/i486/rust-renderer/m03
c02a=experiments/i486/rust-renderer/c02a
bash "$prev/build.sh"
d=out/m03
p=out/m04b
mkdir -p "$p"/{rootfs/binaries,results}
CROSS=${CROSS_COMPILE:-i486-linux-musl-}
CC=$(command -v "${CROSS}gcc"); STRIP=$(command -v "${CROSS}strip")
AR=$(command -v "${CROSS}gcc-ar")
[[ $("$CC" -dumpmachine) == i486-*musl* ]]
flags=(-Os -flto=2 -march=i486 -mtune=i486 -mno-mmx -mno-sse -mno-sse2 -mfpmath=387 -ffunction-sections -fdata-sections -fno-pie -std=gnu11 -DLEXBOR_STATIC)
inc=(-I"$d/src/core" -I"$d/src" -I"$d/src/gfx" -Iout/lexbor-src/source -Iexperiments/i486 -Iout/t01 -include experiments/i486/offline-platform.h)
mapfile -t lex < <(find out/w07e/lexbor-lto -name liblexbor_static.a -type f)
[[ ${#lex[@]} == 1 ]]
python3 "$r/patch.py" gfx out/gfx/gfx-surface.c "$p/gfx-surface.c"
"$CC" "${flags[@]}" -Isrc/gfx -c "$p/gfx-surface.c" -o "$p/gfx-surface.o"
cp out/w07e/lto-glyph-gfx.a "$p/mmap-gfx.a"
"$AR" rcs "$p/mmap-gfx.a" "$p/gfx-surface.o"
for n in paint texture; do
  python3 "$r/patch.py" "$n" "out/c02a/$n.c" "$p/$n.c"
  "$CC" "${flags[@]}" "${inc[@]}" -c "$p/$n.c" -o "$p/$n.o"
done
objs=("$p/paint.o" "$p/texture.o")
for n in layout text anim selection;do objs+=("$d/objects/$n.o");done
link() {
  local name=$1 worker=$2;shift 2
  "$CC" "${flags[@]}" "${inc[@]}" -static -no-pie "$worker" out/r00b/boundaries.c "$c02a/cache.c" "${objs[@]}" "$@" -Wl,--start-group "$d/vector-doc.a" "${lex[0]}" "$p/mmap-gfx.a" -Wl,--end-group -lm -Wl,--gc-sections,-Map,"$p/$name.map" -o "$p/$name.unstripped"
  "$STRIP" --strip-all -o "$p/rootfs/binaries/$name" "$p/$name.unstripped"
}
# Reference renderer still uses original C02a copy path. Preserve actual M04
# binaries for both one-shot oracle and same-run persistent control.
cp out/m04/rootfs/binaries/weststar-all out/m04/rootfs/binaries/weststar-band128 "$p/rootfs/binaries/"
cp out/m04/rootfs/binaries/weststar-session "$p/rootfs/binaries/weststar-session-control"
link weststar-session out/m04/session.c
link weststar-session-stage out/m04/session-stage.c "$m03/phase.c"
"$CC" "${flags[@]}" -Isrc/gfx -static -no-pie "$r/probe.c" "$p/mmap-gfx.a" -lm -Wl,--gc-sections -o "$p/probe"
python3 "$r/guest.py" out/m04/guest.c "$p/guest.c"
for f in "$p"/*.map;do
  if grep -Ei 'lib(harfbuzz|freetype|fontconfig|fribidi|SDL|quickjs|cairo|pango|gtk|wamr|glib-2\.0)' "$f";then exit 1;fi
done
