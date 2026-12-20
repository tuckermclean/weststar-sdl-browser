#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname -- "$0")/../../../.."
r=experiments/i486/rust-renderer/m05
prev=experiments/i486/rust-renderer/m04b
m02=experiments/i486/rust-renderer/m02
m03=experiments/i486/rust-renderer/m03
c02a=experiments/i486/rust-renderer/c02a
bash "$prev/build.sh"
d=out/m03
p=out/m05
mkdir -p "$p"/{rootfs/binaries,results}
CROSS=${CROSS_COMPILE:-i486-linux-musl-}
CC=$(command -v "${CROSS}gcc")
AR=$(command -v "${CROSS}gcc-ar")
NM=$(command -v "${CROSS}nm")
STRIP=$(command -v "${CROSS}strip")
[[ $("$CC" -dumpmachine) == i486-*musl* ]]
base=(-Os -march=i486 -mtune=i486 -mno-mmx -mno-sse -mno-sse2 -mfpmath=387 -ffunction-sections -fdata-sections -fno-pie -std=gnu11 -DLEXBOR_STATIC)
flags=("${base[@]}" -flto=2)
inc=(-I"$d/src/core" -I"$d/src" -I"$d/src/gfx" -Iout/lexbor-src/source -Iexperiments/i486 -Iout/t01 -include experiments/i486/offline-platform.h)
mapfile -t lex < <(find out/w07e/lexbor-lto -name liblexbor_static.a -type f)
[[ ${#lex[@]} == 1 ]]
wraps=(-Wl,--wrap=malloc,--wrap=calloc,--wrap=realloc,--wrap=free,--wrap=strdup,--wrap=strndup,--wrap=ns_malloc,--wrap=ns_malloc0,--wrap=ns_realloc,--wrap=ns_malloc_n,--wrap=ns_malloc0_n,--wrap=ns_realloc_n,--wrap=ns_try_malloc,--wrap=ns_try_malloc0,--wrap=ns_try_malloc_n,--wrap=ns_try_malloc0_n,--wrap=ns_free)
python3 "$r/worker.py" out/m04/session-stage.c "$p/worker.c"
python3 "$r/profile.py" "$m02/profile.c" "$p/profile.c"
python3 "$r/guest.py" out/m04b/guest.c "$p/guest.c"
# Important: all objects retain the M03 style ABI. Only nscore allocator
# entry points use the M02 non-LTO isolation in the profiled sibling.
"$CC" "${base[@]}" "${inc[@]}" -g -c "$d/src/core/ns-mem.c" -o "$p/ns-mem.o"
cp "$d/vector-doc.a" "$p/profile-doc.a"
"$AR" rcs "$p/profile-doc.a" "$p/ns-mem.o"
"$CC" "${base[@]}" -g -Wall -Wextra -Wno-misleading-indentation -Werror -c "$p/profile.c" -o "$p/profile.o"
"$CC" "${base[@]}" -O0 -fno-builtin -static -no-pie "$r/probe.c" "$p/profile.o" "$p/ns-mem.o" "${wraps[@]}" -o "$p/probe"
objs=(out/m04b/paint.o out/m04b/texture.o)
for n in layout text anim selection;do objs+=("$d/objects/$n.o");done
link() {
  local name=$1 doc=$2;shift 2
  "$CC" "${flags[@]}" "${inc[@]}" -g -static -no-pie "$p/worker.c" out/r00b/boundaries.c "$c02a/cache.c" "${objs[@]}" "$@" -Wl,--start-group "$doc" "${lex[0]}" out/m04b/mmap-gfx.a -Wl,--end-group -lm -Wl,--gc-sections,-Map,"$p/$name.map" -o "$p/$name.unstripped"
  "$STRIP" --strip-all -o "$p/rootfs/binaries/$name" "$p/$name.unstripped"
}
cp out/m04b/rootfs/binaries/weststar-session "$p/rootfs/binaries/weststar-session"
# Stage-only build's census is a no-op. True renderer RSS is never inferred
# from the profile tables, which are intentionally large.
link weststar-audit-stage "$d/vector-doc.a" "$r/census.c" "$m03/phase.c"
link weststar-audit-profile "$p/profile-doc.a" -DM05_PROFILE "$r/census.c" "$p/profile.o" "${wraps[@]}"
"$NM" -n -S --defined-only "$p/weststar-audit-profile.unstripped" > "$p/results/profile.symbols"
for f in "$p"/*.map;do
  if grep -Ei 'lib(harfbuzz|freetype|fontconfig|fribidi|SDL|quickjs|cairo|pango|gtk|wamr|glib-2\.0)' "$f";then exit 1;fi
done
