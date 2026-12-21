#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname -- "$0")/../../../.."
r=experiments/i486/rust-renderer/m10
prev=experiments/i486/rust-renderer/m09
c02a=experiments/i486/rust-renderer/c02a
bash "$prev/build.sh"
d=out/m09
p=out/m10
mkdir -p "$p"/{rootfs/binaries,results}
python3 "$r/worker.py" out/m04/session.c "$p/worker.c"
CROSS=${CROSS_COMPILE:-i486-linux-musl-}
CC=$(command -v "${CROSS}gcc")
STRIP=$(command -v "${CROSS}strip")
[[ $("$CC" -dumpmachine) == i486-*musl* ]]
base=(-Os -march=i486 -mtune=i486 -mno-mmx -mno-sse -mno-sse2 -mfpmath=387 -ffunction-sections -fdata-sections -fno-pie -std=gnu11 -DLEXBOR_STATIC)
flags=("${base[@]}" -flto=2)
inc=(-I"$d/src/core" -I"$d/src" -I"$d/src/gfx" -I"$r" -Iout/lexbor-src/source -Iexperiments/i486 -Iout/t01 -include experiments/i486/offline-platform.h)
mapfile -t lex < <(find out/w07e/lexbor-lto -name liblexbor_static.a -type f)
[[ ${#lex[@]} == 1 ]]
objs=()
for n in paint texture layout text anim selection;do objs+=("$d/objects/$n.o");done
cp "$d/rootfs/binaries/weststar-sparse" "$p/rootfs/binaries/"
for mode in mark sample; do
  opt=()
  if [[ $mode == mark ]]; then opt=(-DM10_MARK_ONLY); fi
  "$CC" "${flags[@]}" "${inc[@]}" "${opt[@]}" -g -static -no-pie "$p/worker.c" "$r/trace.c" out/r00b/boundaries.c "$c02a/cache.c" "${objs[@]}" -Wl,--start-group "$d/compact-doc.a" "${lex[0]}" out/m04b/mmap-gfx.a -Wl,--end-group -lm -Wl,--gc-sections,-Map,"$p/weststar-$mode.map" -o "$p/weststar-$mode.unstripped"
  "$STRIP" --strip-all -o "$p/rootfs/binaries/weststar-$mode" "$p/weststar-$mode.unstripped"
  "$CC" "${base[@]}" "${opt[@]}" -Wall -Wextra -Werror -static -no-pie "$r/trace.c" "$r/probe.c" -o "$p/probe-$mode"
done
for f in "$p"/*.map;do
  if grep -Ei 'lib(harfbuzz|freetype|fontconfig|fribidi|SDL|quickjs|cairo|pango|gtk|wamr|glib-2\.0)' "$f";then exit 1;fi
done
