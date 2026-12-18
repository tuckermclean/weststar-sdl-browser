#!/usr/bin/env bash
# W07e: isolated variants, baseline artifacts untouched.
set -euo pipefail
cd "$(dirname -- "${BASH_SOURCE[0]}")/../../.."
d=out/w07e
mkdir -p "$d/generated" "$d/objects"
exec > >(tee "$d/build.log") 2>&1
CROSS=${CROSS_COMPILE:-i486-linux-musl-}
CC=$(command -v "${CROSS}gcc")
AR=$(command -v "${CROSS}ar")
GAR=$(command -v "${CROSS}gcc-ar")
GRANLIB=$(command -v "${CROSS}gcc-ranlib")
STRIP=$(command -v "${CROSS}strip")
NM=$(command -v "${CROSS}nm")
[[ $("$CC" -dumpmachine) == i486-*musl* ]]
python3 experiments/i486/bench/variants.py "$d/generated"
common=(-march=i486 -mtune=i486 -mno-mmx -mno-sse -mno-sse2 -mfpmath=387 -ffunction-sections -fdata-sections -fno-pie -std=gnu11)
flags=(-Os "${common[@]}")
inc=(-Isrc/core -Isrc -Isrc/gfx -Iout/lexbor-src/source -DLEXBOR_STATIC -include experiments/i486/offline-platform.h)
mapfile -t libs < <(find out/lexbor-build -name liblexbor_static.a -type f)
[[ ${#libs[@]} == 1 ]]
objs=(out/layout-objects/*.o)
link(){
 local n=$1 src=$2 bitmap=$3 gfx=$4 doc=$5 lex=$6;shift 6
 "$CC" "${flags[@]}" "${inc[@]}" -static -no-pie "$src" "${objs[@]}" "$bitmap" "$@" -Wl,--start-group "$doc" "$lex" "$gfx" -Wl,--end-group -lm -Wl,--gc-sections,-Map,"$d/$n.map" -o "$d/$n.unstripped"
 "$STRIP" --strip-all -o "$d/$n.bin" "$d/$n.unstripped"
 "$NM" -n -S "$d/$n.unstripped" > "$d/$n.symbols"
}
# Original object files and flags; only change row output in io.
link io "$d/generated/render-io.c" out/bitmap-text.o out/libweststar-gfx.a out/libweststar-document.a "${libs[0]}"
# Glyph fast path only. Preserve all other original objects.
"$CC" "${flags[@]}" -Isrc/gfx -c "$d/generated/gfx-context.c" -o "$d/objects/gfx-context.o"
cp out/libweststar-gfx.a "$d/libglyph-gfx.a"
"$AR" rcs "$d/libglyph-gfx.a" "$d/objects/gfx-context.o"
"$CC" "${flags[@]}" -Isrc -Isrc/gfx -Iexperiments/i486 -c "$d/generated/bitmap-text.c" -o "$d/objects/bitmap-glyph.o"
link glyph experiments/i486/render.c "$d/objects/bitmap-glyph.o" "$d/libglyph-gfx.a" out/libweststar-document.a "${libs[0]}"
# Profile uses exact baseline libraries; overhead is intentionally excluded from comparison.
"$CC" "${flags[@]}" -c experiments/i486/bench/alloc-profile.c -o "$d/objects/alloc-profile.o"
link profile "$d/generated/render-profile.c" out/bitmap-text.o out/libweststar-gfx.a out/libweststar-document.a "${libs[0]}" "$d/objects/alloc-profile.o" -Wl,--wrap=malloc,--wrap=calloc,--wrap=realloc,--wrap=free
# Rebuild every document/raster/lexbor unit with LTO; separate archives for original and candidate.
core=(ns-array ns-base64 ns-checksum ns-error ns-file ns-hash ns-keyfile ns-list ns-log ns-markup ns-mem ns-path ns-strfuncs ns-string ns-uri ns-unicode)
docsrc=(src/dom.c src/html_lexbor.c src/html.c src/xml.c src/datetime.c src/css.c src/css_calc.c src/css_media.c src/css_prop_syntax.c src/css_syntax.c experiments/i486/offline-boundaries.c)
for n in "${core[@]}";do docsrc+=("src/core/$n.c");done
flags=(-Os -flto=2 "${common[@]}")
mkdir -p "$d/lto"
cmake -S out/lexbor-src -B "$d/lexbor-lto" -DCMAKE_SYSTEM_NAME=Linux -DCMAKE_SYSTEM_PROCESSOR=i486 -DCMAKE_C_COMPILER="$CC" -DCMAKE_AR="$GAR" -DCMAKE_RANLIB="$GRANLIB" -DCMAKE_BUILD_TYPE=MinSizeRel -DCMAKE_C_FLAGS="${flags[*]}" -DCMAKE_C_FLAGS_MINSIZEREL=-Os -DLEXBOR_BUILD_STATIC=ON -DLEXBOR_BUILD_SHARED=OFF -DLEXBOR_BUILD_TESTS=OFF -DLEXBOR_BUILD_EXAMPLES=OFF -DLEXBOR_BUILD_UTILS=OFF -DLEXBOR_WITH_PERF=OFF -DLEXBOR_WITHOUT_THREADS=ON
cmake --build "$d/lexbor-lto" --target lexbor_static --parallel 2
mapfile -t llibs < <(find "$d/lexbor-lto" -name liblexbor_static.a -type f)
[[ ${#llibs[@]} == 1 ]]
doctors=()
for src in "${docsrc[@]}";do
 obj="$d/lto/$(basename "$src" .c).o"
 "$CC" "${flags[@]}" "${inc[@]}" -c "$src" -o "$obj";doctors+=("$obj")
done
"$GAR" rcs "$d/lto-document.a" "${doctors[@]}"
objs=()
for src in src/layout.c src/paint.c src/texture.c src/anim.c src/selection.c experiments/i486/layout-boundaries.c;do
 obj="$d/lto/$(basename "$src" .c).o"
 "$CC" "${flags[@]}" "${inc[@]}" -c "$src" -o "$obj";objs+=("$obj")
done
gfxobjs=()
for n in gfx-composite gfx-context gfx-matrix gfx-path gfx-pattern gfx-raster gfx-region gfx-stroke gfx-surface;do
 src=src/gfx/$n.c;[[ $n != gfx-surface ]]||src=out/gfx/gfx-surface.c
 obj="$d/lto/$n.o";"$CC" "${flags[@]}" -Isrc/gfx -c "$src" -o "$obj";gfxobjs+=("$obj")
done
"$GAR" rcs "$d/lto-gfx.a" "${gfxobjs[@]}"
"$CC" "${flags[@]}" -Isrc -Isrc/gfx -c experiments/i486/bitmap-text.c -o "$d/lto/bitmap.o"
link lto experiments/i486/render.c "$d/lto/bitmap.o" "$d/lto-gfx.a" "$d/lto-document.a" "${llibs[0]}"
# Combined variant: same LTO, row output and fast glyph.
"$CC" "${flags[@]}" -Isrc/gfx -c "$d/generated/gfx-context.c" -o "$d/lto/gfx-context.o"
cp "$d/lto-gfx.a" "$d/lto-glyph-gfx.a"
"$GAR" rcs "$d/lto-glyph-gfx.a" "$d/lto/gfx-context.o"
"$CC" "${flags[@]}" -Isrc -Isrc/gfx -Iexperiments/i486 -c "$d/generated/bitmap-text.c" -o "$d/lto/bitmap-glyph.o"
link combined "$d/generated/render-io.c" "$d/lto/bitmap-glyph.o" "$d/lto-glyph-gfx.a" "$d/lto-document.a" "${llibs[0]}"
# Verify bitmap and mixed-range contracts for both raster/bitmap builds.
for n in glyph combined;do
 if [[ $n == glyph ]];then
   flags=(-Os "${common[@]}");bitmap="$d/objects/bitmap-glyph.o";gfx="$d/libglyph-gfx.a"
 else
   flags=(-Os -flto=2 "${common[@]}");bitmap="$d/lto/bitmap-glyph.o";gfx="$d/lto-glyph-gfx.a"
 fi
 for test in bitmap bitmap-ranges;do
   "$CC" "${flags[@]}" -Isrc -Isrc/gfx -static -no-pie experiments/i486/$test-probe.c "$bitmap" "$gfx" -lm -Wl,--gc-sections -o "$d/$n-$test.bin"
 done
done
for f in "$d/"*.bin;do stat -c '%s %n' "$f";done
