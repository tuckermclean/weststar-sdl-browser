#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname -- "$0")/../../../.."
r=experiments/i486/rust-renderer/m03b
m03=experiments/i486/rust-renderer/m03
c02a=experiments/i486/rust-renderer/c02a
bash "$m03/build.sh"
d=out/m03
p=out/m03b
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
# Keep M03 exactly as built by its own script. Only generated worker ordering
# differs for the experiments; all three use the very same engine objects.
cp "$d/rootfs/binaries/weststar-vector" "$p/rootfs/binaries/weststar-vector"
python3 "$r/worker.py" "$d/worker-stage.c" "$p/control-stage.c" control
link weststar-vector-stage "$p/control-stage.c" "$m03/phase.c"
for v in author all;do
  python3 "$r/worker.py" out/r00b/worker.c "$p/$v.c" "$v"
  python3 "$r/worker.py" "$d/worker-stage.c" "$p/$v-stage.c" "$v"
  link "weststar-$v" "$p/$v.c"
  link "weststar-$v-stage" "$p/$v-stage.c" "$m03/phase.c"
done
"$CC" "${flags[@]}" "${inc[@]}" -static -no-pie "$r/probe.c" "$d/vector-doc.a" "${lex[0]}" -lm -Wl,--gc-sections -o "$p/probe"
for f in "$p"/*.map;do
  if grep -Ei 'lib(harfbuzz|freetype|fontconfig|fribidi|SDL|quickjs|cairo|pango|gtk|wamr|glib-2\.0)' "$f";then exit 1;fi
done
