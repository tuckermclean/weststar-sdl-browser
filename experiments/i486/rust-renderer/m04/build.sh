#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname -- "$0")/../../../.."
r=experiments/i486/rust-renderer/m04
strip=experiments/i486/rust-renderer/m03c
previous=experiments/i486/rust-renderer/m03b
m03=experiments/i486/rust-renderer/m03
c02a=experiments/i486/rust-renderer/c02a
bash "$previous/build.sh"
d=out/m03
p=out/m04
mkdir -p "$p"/{rootfs/binaries,results}
CROSS=${CROSS_COMPILE:-i486-linux-musl-}
CC=$(command -v "${CROSS}gcc")
STRIP=$(command -v "${CROSS}strip")
[[ $("$CC" -dumpmachine) == i486-*musl* ]]
flags=(-Os -flto=2 -march=i486 -mtune=i486 -mno-mmx -mno-sse -mno-sse2 -mfpmath=387 -ffunction-sections -fdata-sections -fno-pie -std=gnu11 -DLEXBOR_STATIC)
inc=(-I"$d/src/core" -I"$d/src" -I"$d/src/gfx" -Iout/lexbor-src/source -Iexperiments/i486 -Iout/t01 -include experiments/i486/offline-platform.h)
mapfile -t lex < <(find out/w07e/lexbor-lto -name liblexbor_static.a -type f)
[[ ${#lex[@]} == 1 ]]
objs=()
for n in paint texture layout text anim selection;do objs+=("$d/objects/$n.o");done
link() {
  local name=$1 worker=$2;shift 2
  "$CC" "${flags[@]}" "${inc[@]}" -static -no-pie "$worker" out/r00b/boundaries.c "$c02a/cache.c" "${objs[@]}" "$@" -Wl,--start-group "$d/vector-doc.a" "${lex[0]}" out/w07e/lto-glyph-gfx.a -Wl,--end-group -lm -Wl,--gc-sections,-Map,"$p/$name.map" -o "$p/$name.unstripped"
  "$STRIP" --strip-all -o "$p/rootfs/binaries/$name" "$p/$name.unstripped"
}
# Same engine objects and one-shot 128-row code as M03c; only the session
# loop is new. Rebuild only the baseline, one-shot 128 and session siblings.
cp out/m03b/rootfs/binaries/weststar-all "$p/rootfs/binaries/"
python3 "$strip/worker.py" out/m03b/all.c "$p/band128.c" 128
python3 "$strip/worker.py" out/m03b/all-stage.c "$p/band128-stage.c" 128
link weststar-band128 "$p/band128.c"
python3 "$r/worker.py" "$p/band128.c" "$p/session.c"
python3 "$r/worker.py" "$p/band128-stage.c" "$p/session-stage.c"
link weststar-session "$p/session.c"
link weststar-session-stage "$p/session-stage.c" "$m03/phase.c"
python3 "$r/guest.py" experiments/i486/rust-renderer/m01/guest.c "$p/guest.c"
for f in "$p"/*.map;do
  if grep -Ei 'lib(harfbuzz|freetype|fontconfig|fribidi|SDL|quickjs|cairo|pango|gtk|wamr|glib-2\.0)' "$f";then exit 1;fi
done
