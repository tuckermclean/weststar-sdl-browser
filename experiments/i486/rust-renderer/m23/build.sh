#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname -- "$0")/../../../.."
root=$PWD
r=experiments/i486/rust-renderer/m14
p=out/m23
m=experiments/i486/rust-renderer/m15
x=experiments/i486/rust-renderer/m16
y=experiments/i486/rust-renderer/m17
a=experiments/i486/rust-renderer/m13a2
z=experiments/i486/rust-renderer/m18
u=experiments/i486/rust-renderer/m19
v=experiments/i486/rust-renderer/m20
w=experiments/i486/rust-renderer/m21
k=experiments/i486/rust-renderer/m22
j=experiments/i486/rust-renderer/m23
case ${1:-} in
  --m24) p=out/m24 ;;
  --m25) p=out/m25 ;;
esac
mkdir -p "$p/results"
# M11 is the actual frozen C object graph, not the old H01 engine.
bash experiments/i486/rust-renderer/m11/build.sh
d=out/m09
CROSS=${CROSS_COMPILE:-i486-linux-musl-}
CC=$(command -v "${CROSS}gcc")
AR=$(command -v "${CROSS}gcc-ar")
[[ $("$CC" -dumpmachine) == i486-*musl* ]]
flags=(-Os -march=i486 -mtune=i486 -mno-mmx -mno-sse -mno-sse2 -mfpmath=387 -ffunction-sections -fdata-sections -fno-pie -std=gnu11 -DLEXBOR_STATIC -flto=2)
inc=(-I"$d/src/core" -I"$d/src" -I"$d/src/gfx" -Iout/lexbor-src/source -Iexperiments/i486 -Iout/t01 -include experiments/i486/offline-platform.h)
mapfile -t lex < <(find out/w07e/lexbor-lto -name liblexbor_static.a -type f)
[[ ${#lex[@]} == 1 ]]
objs=()
for n in paint texture layout text anim selection;do objs+=("$d/objects/$n.o");done
# GCC resolves C LTO into a regular ELF relocatable object. Do not pass GCC
# private IR to rustc's LLVM LTO or make a second executable.
python3 "$z/patch-engine.py" "$m/engine.c" "$p/engine.c"
python3 "$u/patch-engine.py" "$p/engine.c"
python3 "$v/patch-engine.py" "$p/engine.c"
python3 "$w/patch-engine.py" "$p/engine.c"
python3 "$k/patch-engine.py" "$p/engine.c"
python3 "$j/patch-engine.py" "$p/engine.c"
if [[ $p == out/m25 ]]; then
  python3 experiments/i486/rust-renderer/m25/patch-engine.py "$p/engine.c"
fi
"$CC" "${flags[@]}" "${inc[@]}" -I"$r" -c "$p/engine.c" -o "$p/abi.o"
# Preserve M11's exact fail-fast offline archive. Only the browser copy
# drops offline-only URL/regex/feature abort stubs.
cp out/m11/compact-doc.a "$p/browser-doc.a"
"$AR" d "$p/browser-doc.a" offline-boundaries.o
! "$AR" t "$p/browser-doc.a" | grep -qx offline-boundaries.o
cp out/m11/compact/css.c "$p/css-generated.c"
python3 "$j/patch-css.py" "$p/css-generated.c"
"$CC" "${flags[@]}" "${inc[@]}" -c "$p/css-generated.c" -o "$p/css.o"
"$AR" rcs "$p/browser-doc.a" "$p/css.o"
[[ $("$AR" t "$p/browser-doc.a" | grep -cx css.o) == 1 ]]
python3 "$w/patch-fallbacks.py" "$a/fallbacks.c" "$p/fallbacks.c"
"$CC" "${flags[@]}" "${inc[@]}" -c "$p/fallbacks.c" -o "$p/fallbacks.o"
python3 "$w/patch-svg.py" src/svg.c "$p/svg-static.c"
"$CC" "${flags[@]}" "${inc[@]}" -c "$p/svg-static.c" -o "$p/svg-static.o"
python3 "$a/patch-text.py" "$d/src/text.c" "$p/text-native.c"
python3 "$y/patch-text.py" "$p/text-native.c" "$p/text-fast.c"
python3 "$u/patch-text.py" "$p/text-fast.c"
"$CC" "${flags[@]}" -I"$p/fonts" "${inc[@]}" -c "$p/text-fast.c" -o "$p/text-native.o"
# Extend the actual W07e raster context which already contains the legacy
# mono blitter. Replace that one archive member; retain all mapped surfaces
# and all original raster/compositing implementation.
cat out/w07e/generated/gfx-context.c "$y/gfx-bitmap.inc" > "$p/gfx-context.c"
"$CC" "${flags[@]}" -Isrc/gfx -c "$p/gfx-context.c" -o "$p/gfx-context.o"
cp out/m04b/mmap-gfx.a "$p/fast-gfx.a"
"$AR" rcs "$p/fast-gfx.a" "$p/gfx-context.o"
[[ $("$AR" t "$p/fast-gfx.a" | grep -cx gfx-context.o) == 1 ]]
"$CC" "${flags[@]}" "${inc[@]}" -static -no-pie "$y/probe.c" "$p/text-native.o" "$p/fast-gfx.a" -lm -Wl,--gc-sections -o "$p/probe"
# Instrument the same frozen M09 painter used by M15. No change to the
# Rust shell, CSS, layout, font or damage policy.
python3 "$x/patch-paint.py" "$d/src/paint.c" "$p/paint-profile.c"
if [[ $p == out/m24 || $p == out/m25 ]]; then
  python3 experiments/i486/rust-renderer/m24/patch-paint.py "$p/paint-profile.c"
fi
if [[ $p == out/m25 ]]; then
  python3 experiments/i486/rust-renderer/m25/patch-boxes.py "$p/paint-profile.c" paint
fi
"$CC" "${flags[@]}" "${inc[@]}" -c "$p/paint-profile.c" -o "$p/paint-profile.o"

cp "$d/src/layout.c" "$p/layout-generated.c"
python3 "$k/patch-layout.py" "$p/layout-generated.c"
if [[ $p == out/m25 ]]; then
  python3 experiments/i486/rust-renderer/m25/patch-boxes.py "$p/layout-generated.c" layout
fi
"$CC" "${flags[@]}" "${inc[@]}" -c "$p/layout-generated.c" -o "$p/layout-generated.o"

for mode in bitmap; do
  objects=()
  for n in paint texture layout text anim selection;do
    if [[ "$n" == text && "$mode" == bitmap ]];then
      objects+=("$p/text-native.o")
    elif [[ "$n" == layout ]];then
      objects+=("$p/layout-generated.o")
    elif [[ "$n" == paint ]];then
      objects+=("$p/paint-profile.o")
    else
      objects+=("$d/objects/$n.o")
    fi
  done
  "$CC" "${flags[@]}" -r -nostdlib -no-pie -flinker-output=nolto-rel \
    "$p/abi.o" "$p/fallbacks.o" "$p/svg-static.o" "${objects[@]}" \
    -Wl,--start-group "$p/browser-doc.a" "${lex[0]}" "$p/fast-gfx.a" -Wl,--end-group \
    -o "$p/engine-$mode.o"
  "${CROSS}nm" -g --defined-only "$p/engine-$mode.o" > "$p/results/engine-$mode.symbols"
  for name in height paint hit close;do grep -E "[[:space:]]m13_$name$" "$p/results/engine-$mode.symbols";done
  open_symbol=m13_open
  if [[ $p == out/m25 ]]; then open_symbol=m25_open; fi
  grep -E "[[:space:]]$open_symbol$" "$p/results/engine-$mode.symbols"
  grep -E "[[:space:]]m18_paint$" "$p/results/engine-$mode.symbols"
  readelf -h "$p/engine-$mode.o" | grep ELF32
done
# Compiler source pins are unchanged. Only the CI checkout is modified.
git config --global --add safe.directory "$root/stele"
test "$(git -C stele rev-parse HEAD)" = b6c7f8bbe3553d831e42b978259e194244d9fa2a
mkdir -p stele/src/bin
python3 "$r/patch-shell.py" experiments/i486/hybrid/stele-weststar.rs "$r/session.rs" stele/src/bin/m13.rs
python3 "$m/patch-replay.py" stele/src/bin/m13.rs
python3 "$z/patch-shell.py" stele/src/bin/m13.rs
python3 "$u/patch-shell.py" stele/src/bin/m13.rs
python3 "$v/patch-shell.py" stele/src/bin/m13.rs
python3 "$w/patch-shell.py" stele/src/bin/m13.rs
if [[ $p == out/m25 ]]; then
  python3 experiments/i486/rust-renderer/m25/patch-shell.py stele/src/bin/m13.rs
  python3 experiments/i486/rust-renderer/m26/patch-present.py stele/src/bin/m13.rs stele/src/surface/mem.rs
  python3 experiments/i486/rust-renderer/m27/patch-webp.py stele
fi
cat "$a/resolve.rs" >> stele/src/bin/m13.rs
# Experiment-only decode cap / first GIF frame: avoids a 64Mpx allocation on a
# 486, not a change to Stele main. PNG/JPEG always decode their encoded bytes.
python3 - <<'PY'
from pathlib import Path
p=Path("stele/src/img/mod.rs"); s=p.read_text()
a="const MAX_DECODE_PIXELS: u64 = 64_000_000;"
assert s.count(a)==1
p.write_text(s.replace(a,"const MAX_DECODE_PIXELS: u64 = 1_048_576;"))
p=Path("stele/src/img/gif.rs");s=p.read_text()
a="            prev_dispose = frame.dispose;\n            prev_rect = Some((left, top, w, h));"
assert s.count(a)==1
p.write_text(s.replace(a,a+"\n            if !frames.is_empty() { break; }"))
PY
cd stele
bash ci/vendor.sh
if [[ $p == out/m25 ]]; then
  python3 "$root/experiments/i486/rust-renderer/m25/patch-decoders.py"
  python3 "$root/experiments/i486/rust-renderer/m27/patch-x11.py" .
fi
GCC_EH="$("${CROSS}gcc" -print-file-name=libgcc_eh.a)"
mkdir -p /tmp/unwindshim
ln -sf "$GCC_EH" /tmp/unwindshim/libunwind.a
export RUSTFLAGS="-L /tmp/unwindshim -Zunstable-options -Cpanic=immediate-abort"
# rustc emits -Bdynamic late in its linker command even for this static target.
# Pass explicit archive paths for the C object's late dependencies; do not
# let an appended -lc accidentally select musl's libc.so.
LIBC_A="$("$CC" -print-file-name=libc.a)"
LIBM_A="$("$CC" -print-file-name=libm.a)"
LIBGCC_A="$("$CC" -print-libgcc-file-name)"
for archive in "$LIBC_A" "$LIBM_A" "$LIBGCC_A"; do
  [[ "$archive" = /* && -f "$archive" && "$archive" = *.a ]]
  printf 'M13 static link archive: %s\n' "$archive"
done
for mode in bitmap; do
  cargo rustc --release --offline --locked --config vendor/cargo-config.toml --bin m13 \
    --target targets/i486-monolith-linux-musl.json -Zbuild-std=std,panic_abort -Zjson-target-spec -- \
    -C "link-arg=$root/$p/engine-$mode.o" -C link-arg=-Wl,--start-group \
    -C "link-arg=$LIBM_A" -C "link-arg=$LIBC_A" -C "link-arg=$LIBGCC_A" -C link-arg=-Wl,--end-group \
    -C "link-arg=-Wl,-Map,$root/$p/results/combined-$mode.map"
  cp target/i486-monolith-linux-musl/release/m13 "$root/$p/stele-$mode"
  if [[ $p == out/m25 ]]; then
    if "${CROSS}objdump" -d "$root/$p/stele-$mode" | grep -E '[[:space:]]cpuid([[:space:]]|$)'; then
      echo "M25 i486 build must run on CPUs without CPUID" >&2
      exit 1
    fi
  fi
done
cd "$root"
cp out/m11/rootfs/binaries/weststar-empty "$p/results/m11-control"
cp stele/src/bin/m13.rs "$p/results/shell-generated.rs"
