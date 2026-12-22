#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname -- "$0")/../../../.."

# Run inside the same builder as m23/build.sh, after its --m25 build.
root=$PWD
p=out/m27-tuned
base=out/m25
d=out/m09
m=experiments/i486/rust-renderer/m27
cross=${CROSS_COMPILE:-i486-linux-musl-}
cc=${cross}gcc
ar=${cross}gcc-ar
flags=(-O2 -march=i486 -mtune=i486 -mno-mmx -mno-sse -mno-sse2 -mfpmath=387
       -ffunction-sections -fdata-sections -fno-pie -std=gnu11 -DLEXBOR_STATIC -flto=2)
inc=(-I"$d/src/core" -I"$d/src" -I"$d/src/gfx" -Iout/lexbor-src/source
     -Iexperiments/i486 -Iout/t01 -include experiments/i486/offline-platform.h)
mapfile -t lex < <(find out/w07e/lexbor-lto -name liblexbor_static.a -type f)
[[ ${#lex[@]} == 1 ]]

mkdir -p "$p"
cp "$base"/{engine.c,css-generated.c,layout-generated.c,paint-profile.c,browser-doc.a} "$p/"
python3 "$m/patch-backgrounds.py" "$p/engine.c" "$p/layout-generated.c" "$p/paint-profile.c"
patch -s "$p/engine.c" < "$m/paint-profile.patch"
python3 "$m/patch-ua.py" "$p/css-generated.c"

for source in engine css-generated layout-generated paint-profile; do
    "$cc" "${flags[@]}" "${inc[@]}" -c "$p/$source.c" -o "$p/$source.o"
done
mv "$p/css-generated.o" "$p/css.o"
"$ar" rcs "$p/browser-doc.a" "$p/css.o"
"$cc" "${flags[@]}" -r -nostdlib -no-pie -flinker-output=nolto-rel \
    "$p/engine.o" "$base/fallbacks.o" "$base/svg-static.o" \
    "$p/paint-profile.o" "$d/objects/texture.o" "$p/layout-generated.o" \
    "$base/text-native.o" "$d/objects/anim.o" "$d/objects/selection.o" \
    -Wl,--start-group "$p/browser-doc.a" "${lex[0]}" "$base/fast-gfx.a" -Wl,--end-group \
    -o "$p/engine-bitmap.o"

cd stele
mkdir -p /tmp/unwindshim
ln -sf "$("$cc" -print-file-name=libgcc_eh.a)" /tmp/unwindshim/libunwind.a
export RUSTFLAGS="-L /tmp/unwindshim -Zunstable-options -Cpanic=immediate-abort"
cargo rustc --release --offline --locked --config vendor/cargo-config.toml --bin m13 \
    --target targets/i486-monolith-linux-musl.json -Zbuild-std=std,panic_abort -Zjson-target-spec -- \
    -C "link-arg=$root/$p/engine-bitmap.o" -C link-arg=-Wl,--start-group \
    -C "link-arg=$("$cc" -print-file-name=libm.a)" \
    -C "link-arg=$("$cc" -print-file-name=libc.a)" \
    -C "link-arg=$("$cc" -print-libgcc-file-name)" \
    -C link-arg=-Wl,--end-group
cp target/i486-monolith-linux-musl/release/m13 "$root/$p/stele-bitmap"
if "${cross}objdump" -d "$root/$p/stele-bitmap" | grep -E '[[:space:]]cpuid([[:space:]]|$)'; then
    exit 1
fi
