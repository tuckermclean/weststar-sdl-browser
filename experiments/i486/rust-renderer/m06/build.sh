#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname -- "$0")/../../../.."
r=experiments/i486/rust-renderer/m06
m05=experiments/i486/rust-renderer/m05
m03=experiments/i486/rust-renderer/m03
c02a=experiments/i486/rust-renderer/c02a
bash "$m05/build.sh"
d=out/m03
p=out/m06
prior=out/m05
mkdir -p "$p"/{rootfs/binaries,objects,results}
python3 "$r/patch.py" "$d/src" out/c02a out/m04b "$p/src"
CROSS=${CROSS_COMPILE:-i486-linux-musl-}
CC=$(command -v "${CROSS}gcc")
AR=$(command -v "${CROSS}gcc-ar")
STRIP=$(command -v "${CROSS}strip")
[[ $("$CC" -dumpmachine) == i486-*musl* ]]
base=(-Os -march=i486 -mtune=i486 -mno-mmx -mno-sse -mno-sse2 -mfpmath=387 -ffunction-sections -fdata-sections -fno-pie -std=gnu11 -DLEXBOR_STATIC)
flags=("${base[@]}" -flto=2)
inc=(-I"$p/src/core" -I"$p/src" -I"$p/src/gfx" -Iout/lexbor-src/source -Iexperiments/i486 -Iout/t01 -include experiments/i486/offline-platform.h)
mapfile -t lex < <(find out/w07e/lexbor-lto -name liblexbor_static.a -type f)
[[ ${#lex[@]} == 1 ]]
wraps=(-Wl,--wrap=malloc,--wrap=calloc,--wrap=realloc,--wrap=free,--wrap=strdup,--wrap=strndup,--wrap=ns_malloc,--wrap=ns_malloc0,--wrap=ns_realloc,--wrap=ns_malloc_n,--wrap=ns_malloc0_n,--wrap=ns_realloc_n,--wrap=ns_try_malloc,--wrap=ns_try_malloc0,--wrap=ns_try_malloc_n,--wrap=ns_try_malloc0_n,--wrap=ns_free)
doc=()
for n in dom html_lexbor html xml datetime css css_calc css_media css_prop_syntax css_syntax;do
  "$CC" "${flags[@]}" "${inc[@]}" -c "$p/src/$n.c" -o "$p/objects/$n.o"
  doc+=("$p/objects/$n.o")
done
for n in ns-array ns-base64 ns-checksum ns-error ns-file ns-hash ns-keyfile ns-list ns-log ns-markup ns-mem ns-path ns-strfuncs ns-string ns-uri ns-unicode;do
  "$CC" "${flags[@]}" "${inc[@]}" -c "$p/src/core/$n.c" -o "$p/objects/$n.o"
  doc+=("$p/objects/$n.o")
done
"$CC" "${flags[@]}" "${inc[@]}" -c experiments/i486/offline-boundaries.c -o "$p/objects/offline-boundaries.o"
doc+=("$p/objects/offline-boundaries.o")
"$AR" rcs "$p/compact-doc.a" "${doc[@]}"
cp "$p/compact-doc.a" "$p/profile-doc.a"
"$AR" rcs "$p/profile-doc.a" "$prior/ns-mem.o"
objs=()
for n in paint texture layout text anim selection;do
  "$CC" "${flags[@]}" "${inc[@]}" -c "$p/src/$n.c" -o "$p/objects/$n.o"
  objs+=("$p/objects/$n.o")
done
link() {
  local name=$1 doc=$2 worker=$3;shift 3
  "$CC" "${flags[@]}" "${inc[@]}" -g -static -no-pie "$worker" out/r00b/boundaries.c "$c02a/cache.c" "${objs[@]}" "$@" -Wl,--start-group "$doc" "${lex[0]}" out/m04b/mmap-gfx.a -Wl,--end-group -lm -Wl,--gc-sections,-Map,"$p/$name.map" -o "$p/$name.unstripped"
  "$STRIP" --strip-all -o "$p/rootfs/binaries/$name" "$p/$name.unstripped"
}
cp "$prior/rootfs/binaries/weststar-session" "$prior/rootfs/binaries/weststar-audit-profile" "$p/rootfs/binaries/"
link weststar-compact "$p/compact-doc.a" out/m04/session.c
link weststar-compact-profile "$p/profile-doc.a" "$prior/worker.c" -DM05_PROFILE "$m05/census.c" "$prior/profile.o" "${wraps[@]}"
for probe in "$r/probe.c" "$m03/probe.c";do
  name=probe; [[ $probe == "$m03/probe.c" ]] && name=sharing-probe
  "$CC" "${flags[@]}" "${inc[@]}" -static -no-pie "$probe" "$p/compact-doc.a" "${lex[0]}" -lm -Wl,--gc-sections -o "$p/$name"
done
for f in "$p"/*.map;do
  if grep -Ei 'lib(harfbuzz|freetype|fontconfig|fribidi|SDL|quickjs|cairo|pango|gtk|wamr|glib-2\.0)' "$f";then exit 1;fi
done
