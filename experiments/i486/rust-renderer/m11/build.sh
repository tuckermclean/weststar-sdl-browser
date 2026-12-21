#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname -- "$0")/../../../.."
r=experiments/i486/rust-renderer/m11
m10=experiments/i486/rust-renderer/m10
c02a=experiments/i486/rust-renderer/c02a
bash "$m10/build.sh"
d=out/m09
p=out/m11
prior=out/m05
mkdir -p "$p"/{rootfs/binaries,results,control,compact,control-profile,compact-profile}
CROSS=${CROSS_COMPILE:-i486-linux-musl-}
CC=$(command -v "${CROSS}gcc")
AR=$(command -v "${CROSS}gcc-ar")
STRIP=$(command -v "${CROSS}strip")
[[ $("$CC" -dumpmachine) == i486-*musl* ]]
base=(-Os -march=i486 -mtune=i486 -mno-mmx -mno-sse -mno-sse2 -mfpmath=387 -ffunction-sections -fdata-sections -fno-pie -std=gnu11 -DLEXBOR_STATIC)
flags=("${base[@]}" -flto=2)
inc=(-I"$d/src/core" -I"$d/src" -I"$d/src/gfx" -Iout/lexbor-src/source -Iexperiments/i486 -Iout/t01 -include experiments/i486/offline-platform.h)
mapfile -t lex < <(find out/w07e/lexbor-lto -name liblexbor_static.a -type f)
[[ ${#lex[@]} == 1 ]]
wraps=(-Wl,--wrap=malloc,--wrap=calloc,--wrap=realloc,--wrap=free,--wrap=strdup,--wrap=strndup,--wrap=ns_malloc,--wrap=ns_malloc0,--wrap=ns_realloc,--wrap=ns_malloc_n,--wrap=ns_malloc0_n,--wrap=ns_try_malloc,--wrap=ns_try_malloc0,--wrap=ns_try_malloc_n,--wrap=ns_try_malloc0_n,--wrap=ns_free)
python3 "$r/patch.py" "$d/src/css.c" "$p/control/css.c" control
python3 "$r/patch.py" "$d/src/css.c" "$p/compact/css.c" compact
python3 "$r/profile.py" "$prior/profile.c" "$p/profile.c"
"$CC" "${base[@]}" -g -Wall -Wextra -Wno-misleading-indentation -Werror -c "$p/profile.c" -o "$p/profile.o"
objs=()
for n in paint texture layout text anim selection;do objs+=("$d/objects/$n.o");done
link() {
  local name=$1 doc=$2 worker=$3;shift 3
  "$CC" "${flags[@]}" "${inc[@]}" -g -static -no-pie "$worker" out/r00b/boundaries.c "$c02a/cache.c" "${objs[@]}" "$@" -Wl,--start-group "$doc" "${lex[0]}" out/m04b/mmap-gfx.a -Wl,--end-group -lm -Wl,--gc-sections,-Map,"$p/$name.map" -o "$p/$name.unstripped"
  "$STRIP" --strip-all -o "$p/rootfs/binaries/$name" "$p/$name.unstripped"
}
cp "$d/rootfs/binaries/weststar-sparse" "$p/rootfs/binaries/"
cp out/m10/rootfs/binaries/weststar-mark "$p/rootfs/binaries/"
# Replace ONLY the CSS object. Original M09 control is not relinked.
"$CC" "${flags[@]}" "${inc[@]}" -c "$p/compact/css.c" -o "$p/compact/css.o"
cp "$d/compact-doc.a" "$p/compact-doc.a"
"$AR" rcs "$p/compact-doc.a" "$p/compact/css.o"
link weststar-empty "$p/compact-doc.a" out/m04/session.c
link weststar-empty-mark "$p/compact-doc.a" out/m10/worker.c "$m10/trace.c" -DM10_MARK_ONLY
for mode in control compact; do
  "$CC" "${flags[@]}" "${inc[@]}" -g -DM11_DIAG -c "$p/$mode/css.c" -o "$p/$mode-profile/css.o"
  cp "$d/profile-doc.a" "$p/$mode-profile.a"
  "$AR" rcs "$p/$mode-profile.a" "$p/$mode-profile/css.o"
  link "weststar-$mode-profile" "$p/$mode-profile.a" "$prior/worker.c" -DM05_PROFILE "$d/src/m09-census.c" "$p/profile.o" "${wraps[@]}"
  "${CROSS}nm" -n -S --defined-only "$p/weststar-$mode-profile.unstripped" > "$p/results/$mode.symbols"
  # The probe uses the real parser and frees nested/invalid selectors.
  # Link a probe-only CSS object in place of the archived CSS TU.
  "$CC" "${flags[@]}" "${inc[@]}" -DM11_PROBE -c "$p/$mode/css.c" -o "$p/$mode/css.o"
  cp "$d/compact-doc.a" "$p/$mode-probe.a"
  "$AR" rcs "$p/$mode-probe.a" "$p/$mode/css.o"
  "$CC" "${flags[@]}" "${inc[@]}" -static -no-pie "$r/probe.c" -Wl,--start-group "$p/$mode-probe.a" "${lex[0]}" -Wl,--end-group -lm -Wl,--gc-sections -o "$p/probe-$mode"
done
for f in "$p"/*.map;do
  if grep -Ei 'lib(harfbuzz|freetype|fontconfig|fribidi|SDL|quickjs|cairo|pango|gtk|wamr|glib-2\.0)' "$f";then exit 1;fi
done
