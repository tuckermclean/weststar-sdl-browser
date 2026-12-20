#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname -- "$0")/../../../.."
r=experiments/i486/rust-renderer/m03
c02a=experiments/i486/rust-renderer/c02a
m02=experiments/i486/rust-renderer/m02
bash "$c02a/build.sh"
d=out/w07e2
o=out/c02a
p=out/m03
mkdir -p "$p"/{rootfs/binaries,objects,results}
python3 "$r/patch.py" "$d/src" "$d/css-both.c" "$p"
python3 "$m02/patch.py" out/r00b/worker.c "$p/worker-stage.c"
CROSS=${CROSS_COMPILE:-i486-linux-musl-}
CC=$(command -v "${CROSS}gcc")
AR=$(command -v "${CROSS}gcc-ar")
STRIP=$(command -v "${CROSS}strip")
[[ $("$CC" -dumpmachine) == i486-*musl* ]]
flags=(-Os -flto=2 -march=i486 -mtune=i486 -mno-mmx -mno-sse -mno-sse2 -mfpmath=387 -ffunction-sections -fdata-sections -fno-pie -std=gnu11 -DLEXBOR_STATIC)
inc_for(){ inc=(-I"$1/core" -I"$1" -I"$1/gfx" -Iout/lexbor-src/source -Iexperiments/i486 -Iout/t01 -include experiments/i486/offline-platform.h); }
mapfile -t lex < <(find out/w07e/lexbor-lto -name liblexbor_static.a -type f)
[[ ${#lex[@]} == 1 ]]
compile(){ "$CC" "${flags[@]}" "${inc[@]}" -c "$1" -o "$2"; }
link() {
  local name=$1 worker=$2 doc=$3;shift 3
  "$CC" "${flags[@]}" "${inc[@]}" -static -no-pie "$worker" out/r00b/boundaries.c "$c02a/cache.c" "$@" -Wl,--start-group "$doc" "${lex[0]}" out/w07e/lto-glyph-gfx.a -Wl,--end-group -lm -Wl,--gc-sections,-Map,"$p/$name.map" -o "$p/$name.unstripped"
  "$STRIP" --strip-all -o "$p/rootfs/binaries/$name" "$p/$name.unstripped"
}
cp "$o/binaries/weststar-cache" "$p/rootfs/binaries/weststar-cache"
inc_for "$d/src"
link weststar-stage "$p/worker-stage.c" "$d/both-doc.a" "$m02/phase.c" "$o/paint.o" "$o/texture.o" "$o/layout.o" "$o/text.o" "$d/compact/anim.o" "$d/compact/selection.o"
# ns_style changes ABI: rebuild ALL the document/layout/paint/text consumers
# in the disposable tree, rather than mixing layouts from two ABIs.
inc_for "$p/src"
doc=()
for n in dom html_lexbor html xml datetime css css_calc css_media css_prop_syntax css_syntax; do
  compile "$p/src/$n.c" "$p/objects/$n.o"; doc+=("$p/objects/$n.o")
done
for n in ns-array ns-base64 ns-checksum ns-error ns-file ns-hash ns-keyfile ns-list ns-log ns-markup ns-mem ns-path ns-strfuncs ns-string ns-uri ns-unicode; do
  compile "$p/src/core/$n.c" "$p/objects/$n.o"; doc+=("$p/objects/$n.o")
done
compile experiments/i486/offline-boundaries.c "$p/objects/offline-boundaries.o"
doc+=("$p/objects/offline-boundaries.o")
"$AR" rcs "$p/vector-doc.a" "${doc[@]}"
objs=()
for n in paint texture layout text;do
  compile "$o/$n.c" "$p/objects/$n.o"; objs+=("$p/objects/$n.o")
done
for n in anim selection;do
  compile "$p/src/$n.c" "$p/objects/$n.o"; objs+=("$p/objects/$n.o")
done
link weststar-vector out/r00b/worker.c "$p/vector-doc.a" "${objs[@]}"
link weststar-vector-stage "$p/worker-stage.c" "$p/vector-doc.a" "$r/phase.c" "${objs[@]}"
# Direct cascade/refcount/COW assertions with the actual compact ABI.
"$CC" "${flags[@]}" "${inc[@]}" -static -no-pie "$r/probe.c" "$p/vector-doc.a" "${lex[0]}" -lm -Wl,--gc-sections -o "$p/probe"
"$CC" "${flags[@]}" "${inc[@]}" -DTEST_CSS=1 -static -no-pie experiments/i486/document-probe.c "$p/vector-doc.a" "${lex[0]}" -lm -Wl,--gc-sections -o "$p/document-probe"
for f in "$p"/*.map;do
  if grep -Ei 'lib(harfbuzz|freetype|fontconfig|fribidi|SDL|quickjs|cairo|pango|gtk|wamr|glib-2\.0)' "$f";then exit 1;fi
done
