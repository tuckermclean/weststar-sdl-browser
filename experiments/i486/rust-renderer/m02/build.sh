#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname -- "$0")/../../../.."
r=experiments/i486/rust-renderer/m02
c02a=experiments/i486/rust-renderer/c02a
bash "$c02a/build.sh"
d=out/w07e2
o=out/c02a
p=out/m02
mkdir -p "$p"
python3 "$r/patch.py" out/r00b/worker.c "$p/worker.c"
CROSS=${CROSS_COMPILE:-i486-linux-musl-}
CC=$(command -v "${CROSS}gcc")
AR=$(command -v "${CROSS}gcc-ar")
STRIP=$(command -v "${CROSS}strip")
NM=$(command -v "${CROSS}nm")
base=(-Os -march=i486 -mtune=i486 -mno-mmx -mno-sse -mno-sse2 -mfpmath=387 -ffunction-sections -fdata-sections -fno-pie -std=gnu11 -DLEXBOR_STATIC)
flags=("${base[@]}" -flto=2)
inc=(-I"$d/src/core" -I"$d/src" -I"$d/src/gfx" -Iout/lexbor-src/source -Iexperiments/i486 -Iout/t01 -include experiments/i486/offline-platform.h)
mapfile -t lex < <(find out/w07e/lexbor-lto -name liblexbor_static.a -type f)
[[ ${#lex[@]} == 1 ]]
wraps=(-Wl,--wrap=malloc,--wrap=calloc,--wrap=realloc,--wrap=free,--wrap=strdup,--wrap=strndup,--wrap=ns_malloc,--wrap=ns_malloc0,--wrap=ns_realloc,--wrap=ns_malloc_n,--wrap=ns_malloc0_n,--wrap=ns_realloc_n,--wrap=ns_try_malloc,--wrap=ns_try_malloc0,--wrap=ns_try_malloc_n,--wrap=ns_try_malloc0_n,--wrap=ns_free)
# Only the profile variant isolates nscore allocator entry points from LTO to
# retain engine callers. The checkpoint-only variant keeps all C02a objects.
"$CC" "${base[@]}" "${inc[@]}" -g -c "$d/src/core/ns-mem.c" -o "$p/ns-mem.o"
cp "$d/both-doc.a" "$p/profile-doc.a"
"$AR" rcs "$p/profile-doc.a" "$p/ns-mem.o"
"$CC" "${base[@]}" -Wall -Wextra -Wno-misleading-indentation -Werror -g -c "$r/profile.c" -o "$p/profile.o"
"$CC" "${base[@]}" -Wall -Wextra -Werror -c "$r/phase.c" -o "$p/phase.o"
link() {
  local name=$1 doc=$2 instrument=$3;shift 3
  "$CC" "${flags[@]}" "${inc[@]}" -g -static -no-pie "$p/worker.c" out/r00b/boundaries.c "$c02a/cache.c" "$instrument" "$o/paint.o" "$o/texture.o" "$o/layout.o" "$o/text.o" "$d/compact/anim.o" "$d/compact/selection.o" -Wl,--start-group "$doc" "${lex[0]}" out/w07e/lto-glyph-gfx.a -Wl,--end-group -lm "$@" -Wl,--gc-sections,-Map,"$p/$name.map" -o "$p/$name.unstripped"
  "$NM" -n -S --defined-only "$p/$name.unstripped" > "$p/$name.symbols"
  "$STRIP" --strip-all -o "$p/rootfs/binaries/$name" "$p/$name.unstripped"
}
mkdir -p "$p/rootfs/binaries"
cp "$o/binaries/weststar-cache" "$p/rootfs/binaries/weststar-cache"
link weststar-stage "$d/both-doc.a" "$p/phase.o"
link weststar-profile "$p/profile-doc.a" "$p/profile.o" "${wraps[@]}"
"$CC" "${base[@]}" -O0 -fno-builtin -static -no-pie "$r/probe.c" "$p/profile.o" "$p/ns-mem.o" "${wraps[@]}" -o "$p/probe"
cp "$p/weststar-profile.symbols" "$p/results/"
