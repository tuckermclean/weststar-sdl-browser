#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname -- "${BASH_SOURCE[0]}")/../../.."
d=out/w07e2
mkdir -p "$d"
exec > >(tee "$d/build.log") 2>&1
python3 experiments/i486/bench/compact-values.py "$d"
CROSS=${CROSS_COMPILE:-i486-linux-musl-}
CC=$(command -v "${CROSS}gcc")
AR=$(command -v "${CROSS}gcc-ar")
STRIP=$(command -v "${CROSS}strip")
NM=$(command -v "${CROSS}nm")
base=(-Os -march=i486 -mtune=i486 -mno-mmx -mno-sse -mno-sse2 -mfpmath=387 -ffunction-sections -fdata-sections -fno-pie -std=gnu11 -DLEXBOR_STATIC)
flags=("${base[@]}" -flto=2)
mapfile -t lex < <(find out/w07e/lexbor-lto -name liblexbor_static.a -type f)
mapfile -t plainlex < <(find out/lexbor-build -name liblexbor_static.a -type f)
[[ ${#lex[@]} == 1 && ${#plainlex[@]} == 1 ]]
core=(ns-array ns-base64 ns-checksum ns-error ns-file ns-hash ns-keyfile ns-list ns-log ns-markup ns-mem ns-path ns-strfuncs ns-string ns-uri ns-unicode)
docsrc=(dom html_lexbor html xml datetime css css_calc css_media css_prop_syntax css_syntax)
layoutsrc=(layout paint texture anim selection)
inc_for(){ inc=(-I"$1/core" -I"$1" -I"$1/gfx" -Iout/lexbor-src/source -include experiments/i486/offline-platform.h); }
compile(){ "$CC" "${flags[@]}" "${inc[@]}" -c "$1" -o "$2"; }
link(){
 local n=$1 src=$2 bitmap=$3 gfx=$4 doc=$5 lx=$6;shift 6
 "$CC" "${flags[@]}" "${inc[@]}" -static -no-pie "$src" "${objs[@]}" "$bitmap" "$@" -Wl,--start-group "$doc" "$lx" "$gfx" -Wl,--end-group -lm -Wl,--gc-sections,-Map,"$d/$n.map" -o "$d/$n.unstripped"
 "$STRIP" --strip-all -o "$d/$n.bin" "$d/$n.unstripped"
 "$NM" -n -S "$d/$n.unstripped" > "$d/$n.symbols"
}
# CSS lifetime-only candidate reuses exactly the combined LTO object set.
inc_for src
mkdir -p "$d/lifetime"
compile "$d/css-lifetime.c" "$d/lifetime/css.o"
compile "$d/layout-lifetime.c" "$d/lifetime/layout.o"
cp out/w07e/lto-document.a "$d/lifetime-doc.a"
"$AR" rcs "$d/lifetime-doc.a" "$d/lifetime/css.o"
objs=("$d/lifetime/layout.o")
for n in paint texture anim selection layout-boundaries;do objs+=("out/w07e/lto/$n.o");done
link lifetime "$d/render-lifetime.c" out/w07e/lto/bitmap-glyph.o out/w07e/lto-glyph-gfx.a "$d/lifetime-doc.a" "${lex[0]}"
"$CC" "${base[@]}" "${inc[@]}" -static -no-pie experiments/i486/bench/value-sizes.c -o "$d/sizes-original.bin"
# Rebuild every engine TU against compact ABI; no mixing old CSS layout objects.
inc_for "$d/src"
mkdir -p "$d/compact" "$d/both"
doctors=()
for n in "${docsrc[@]}";do compile "$d/src/$n.c" "$d/compact/$n.o";doctors+=("$d/compact/$n.o");done
for n in "${core[@]}";do compile "$d/src/core/$n.c" "$d/compact/$n.o";doctors+=("$d/compact/$n.o");done
compile experiments/i486/offline-boundaries.c "$d/compact/offline-boundaries.o";doctors+=("$d/compact/offline-boundaries.o")
"$AR" rcs "$d/compact-doc.a" "${doctors[@]}"
objs=()
for n in "${layoutsrc[@]}";do compile "$d/src/$n.c" "$d/compact/$n.o";objs+=("$d/compact/$n.o");done
compile experiments/i486/layout-boundaries.c "$d/compact/layout-boundaries.o";objs+=("$d/compact/layout-boundaries.o")
"$CC" "${flags[@]}" "${inc[@]}" -Iexperiments/i486 -c out/w07e/generated/bitmap-text.c -o "$d/compact/bitmap-glyph.o"
link compact out/w07e/generated/render-io.c "$d/compact/bitmap-glyph.o" out/w07e/lto-glyph-gfx.a "$d/compact-doc.a" "${lex[0]}"
"$CC" "${base[@]}" "${inc[@]}" -static -no-pie experiments/i486/bench/value-sizes.c -o "$d/sizes-compact.bin"
compile "$d/css-both.c" "$d/both/css.o"
compile "$d/layout-both.c" "$d/both/layout.o"
cp "$d/compact-doc.a" "$d/both-doc.a"
"$AR" rcs "$d/both-doc.a" "$d/both/css.o"
objs=("$d/both/layout.o")
for n in paint texture anim selection layout-boundaries;do objs+=("$d/compact/$n.o");done
link both "$d/render-lifetime.c" "$d/compact/bitmap-glyph.o" out/w07e/lto-glyph-gfx.a "$d/both-doc.a" "${lex[0]}"
# Independent DOM/cascade regression under compact ABI.
"$CC" "${flags[@]}" "${inc[@]}" -DTEST_CSS=1 -static -no-pie experiments/i486/document-probe.c "$d/compact-doc.a" "${lex[0]}" -lm -Wl,--gc-sections -o "$d/compact-cascade.bin"
# Detail profiles use non-LTO builds to preserve useful callsites.
flags=("${base[@]}")
inc_for src
mkdir -p "$d/profile" "$d/compact-profile"
wraps=(-Wl,--wrap=malloc,--wrap=calloc,--wrap=realloc,--wrap=free,--wrap=ns_malloc,--wrap=ns_malloc0,--wrap=ns_realloc,--wrap=ns_malloc_n,--wrap=ns_malloc0_n,--wrap=ns_realloc_n,--wrap=ns_try_malloc,--wrap=ns_try_malloc0,--wrap=ns_try_malloc_n,--wrap=ns_try_malloc0_n,--wrap=ns_free)
compile experiments/i486/bench/alloc-profile-v2.c "$d/profile/alloc-profile.o"
compile "$d/css-profile.c" "$d/profile/css.o"
cp out/libweststar-document.a "$d/profile-doc.a"
"$AR" rcs "$d/profile-doc.a" "$d/profile/css.o"
objs=(out/layout-objects/*.o)
link profile2 out/w07e/generated/render-profile.c out/bitmap-text.o out/libweststar-gfx.a "$d/profile-doc.a" "${plainlex[0]}" "$d/profile/alloc-profile.o" "${wraps[@]}"
inc_for "$d/src"
doctors=()
for n in "${docsrc[@]}";do
 f="$d/src/$n.c";[[ $n != css ]]||f="$d/css-compact-profile.c"
 compile "$f" "$d/compact-profile/$n.o";doctors+=("$d/compact-profile/$n.o")
done
for n in "${core[@]}";do compile "$d/src/core/$n.c" "$d/compact-profile/$n.o";doctors+=("$d/compact-profile/$n.o");done
compile experiments/i486/offline-boundaries.c "$d/compact-profile/offline-boundaries.o";doctors+=("$d/compact-profile/offline-boundaries.o")
"$AR" rcs "$d/compact-profile-doc.a" "${doctors[@]}"
objs=()
for n in "${layoutsrc[@]}";do compile "$d/src/$n.c" "$d/compact-profile/$n.o";objs+=("$d/compact-profile/$n.o");done
compile experiments/i486/layout-boundaries.c "$d/compact-profile/layout-boundaries.o";objs+=("$d/compact-profile/layout-boundaries.o")
"$CC" "${flags[@]}" "${inc[@]}" -Iexperiments/i486 -c experiments/i486/bitmap-text.c -o "$d/compact-profile/bitmap.o"
link compact-profile out/w07e/generated/render-profile.c "$d/compact-profile/bitmap.o" out/libweststar-gfx.a "$d/compact-profile-doc.a" "${plainlex[0]}" "$d/profile/alloc-profile.o" "${wraps[@]}"
for f in "$d/"*.bin;do stat -c '%s %n' "$f";done
