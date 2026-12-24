#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname -- "$0")/../../../.."

# Run inside the same builder as m23/build.sh, after its --m25 build.
root=$PWD
p=out/m27-tuned
reading=false
case ${1:-} in
    --resample) p=out/m27-resample ;;
    --incremental) p=out/m28 ;;
    --reading) p=out/m35; reading=true ;;
esac
base=out/m25
d=out/m09
m=experiments/i486/rust-renderer/m27
incremental=experiments/i486/rust-renderer/m28
reading_sources=experiments/i486/rust-renderer/m35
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
extra_objects=()
if [[ $p == out/m28 || $reading == true ]]; then
    cp experiments/i486/rust-renderer/m25/images.inc "$p/images.inc"
    python3 "$incremental/patch-engine.py" "$p/engine.c" "$p/images.inc" "$p/paint-profile.c"
    python3 "$incremental/patch-progressive.py" "$p/engine.c" "$p/images.inc" "$p/layout-generated.c"
    python3 "$incremental/patch-scroll-cache.py" "$p/engine.c" "$p/images.inc"
    python3 "$incremental/patch-browser.py" "$p/engine.c" "$p/layout-generated.c"
    python3 "$incremental/patch-render-cache.py" "$p/engine.c"
    python3 "$incremental/patch-css-lookahead.py" "$p/engine.c"
    "$cc" "${flags[@]}" "${inc[@]}" -c "$d/src/forms.c" -o "$p/forms.o"
    extra_objects=("$p/forms.o")
fi

if $reading; then
    cp "$d/src/css_media.c" "$p/css_media.c"
    python3 "$reading_sources/patch-reading.py" "$p/engine.c" "$p/css-generated.c" \
        "$p/layout-generated.c" "$p/css_media.c"
    python3 experiments/i486/rust-renderer/m36/patch-conformance.py \
        "$p/engine.c" "$p/layout-generated.c" "$p/css-generated.c" \
        "$p/paint-profile.c" "$p/images.inc"
    python3 experiments/i486/rust-renderer/m37/patch-interaction.py engine \
        "$p/engine.c" "$p/layout-generated.c"
    python3 experiments/i486/rust-renderer/m38/patch-geometry.py \
        "$p/engine.c" "$p/paint-profile.c"
    python3 experiments/i486/rust-renderer/m39/patch-inset.py "$p/paint-profile.c"
    python3 experiments/i486/rust-renderer/m41/patch.py engine "$p/engine.c"
    python3 experiments/i486/rust-renderer/m41/patch.py css "$p/css-generated.c"
    python3 experiments/i486/rust-renderer/m42/patch.py engine "$p/engine.c"
    "$cc" "${flags[@]}" -Os "${inc[@]}" -c "$p/css_media.c" -o "$p/css_media.o"
    "$ar" rcs "$p/browser-doc.a" "$p/css_media.o"
fi
for source in engine css-generated layout-generated paint-profile; do
    "$cc" "${flags[@]}" "${inc[@]}" -c "$p/$source.c" -o "$p/$source.o"
done
mv "$p/css-generated.o" "$p/css.o"
"$ar" rcs "$p/browser-doc.a" "$p/css.o"
gfx=$base/fast-gfx.a
text=$base/text-native.o
svg=$base/svg-static.o
if [[ $p != out/m27-tuned ]]; then
    cp src/gfx/gfx-pattern.c "$p/pattern.c"
    python3 "$m/patch-downsample.py" "$p/pattern.c"
    gfx=$p/fast-gfx.a
    cp "$base/fast-gfx.a" "$gfx"
    if $reading; then
        cp "$base"/{text-fast.c,gfx-context.c,svg-static.c} "$p/"
        cp src/gfx/gfx-raster.c "$p/"
        python3 "$reading_sources/patch-text.py" "$p/text-fast.c" "$p/gfx-context.c"
        python3 "$reading_sources/patch-graphics.py" "$p/gfx-raster.c" "$p/gfx-context.c" \
            "$p/svg-static.c" "$p/pattern.c"
        python3 experiments/i486/rust-renderer/m39/patch-inset.py --pattern "$p/pattern.c"
        python3 experiments/i486/rust-renderer/m40/patch-gradient.py "$p/gfx-context.c"
        python3 experiments/i486/rust-renderer/m41/patch.py gfx "$p/gfx-context.c"
        for source in gfx-context gfx-raster; do
            "$cc" "${flags[@]}" -Os -Isrc/gfx -c "$p/$source.c" -o "$p/$source.o"
        done
        "$ar" rcs "$gfx" "$p/gfx-context.o" "$p/gfx-raster.o"
        text=$p/text-native.o
        svg=$p/svg-static.o
        "$cc" "${flags[@]}" -Os -I"$base/fonts" "${inc[@]}" -c "$p/text-fast.c" -o "$text"
        "$cc" "${flags[@]}" -Os "${inc[@]}" -c "$p/svg-static.c" -o "$svg"
    fi
    "$cc" "${flags[@]}" -Os -Isrc/gfx -c "$p/pattern.c" -o "$p/gfx-pattern.o"
    "$ar" rcs "$gfx" "$p/gfx-pattern.o"
fi
"$cc" "${flags[@]}" -r -nostdlib -no-pie -flinker-output=nolto-rel \
    "$p/engine.o" "${extra_objects[@]}" "$base/fallbacks.o" "$svg" \
    "$p/paint-profile.o" "$d/objects/texture.o" "$p/layout-generated.o" \
    "$text" "$d/objects/anim.o" "$d/objects/selection.o" \
    -Wl,--start-group "$p/browser-doc.a" "${lex[0]}" "$gfx" -Wl,--end-group \
    -o "$p/engine-bitmap.o"

# Cargo does not track the contents of external linker inputs.
digest=$(sha256sum "$p/engine-bitmap.o" | cut -d ' ' -f1)
cp --remove-destination "$p/engine-bitmap.o" "$p/engine-$digest.o"

cd stele
export CARGO_TARGET_DIR="$PWD/target"
if [[ $p == out/m28 || $reading == true ]]; then
    CARGO_TARGET_DIR="${M28_CARGO_TARGET_DIR:-$root/$p/rust-target}"
    vendor=vendor/protolith-0.1.0
    backup=$(mktemp -d "$root/$p/shell.XXXXXXXX")
    cp src/bin/m13.rs src/fetch/http1.rs "$vendor/src/pixel.rs" "$vendor/src/x11/connection.rs" \
        "$vendor/.cargo-checksum.json" "$backup/"
    restore() {
        mv "$backup/m13.rs" src/bin/m13.rs
        mv "$backup/http1.rs" src/fetch/http1.rs
        mv "$backup/connection.rs" "$vendor/src/x11/connection.rs"
        mv "$backup/pixel.rs" "$vendor/src/pixel.rs"
        mv "$backup/.cargo-checksum.json" "$vendor/.cargo-checksum.json"
        rmdir "$backup"
    }
    trap restore EXIT
    python3 "$root/$incremental/patch-http-limit.py" src/fetch/http1.rs
    python3 "$root/$incremental/patch-shell.py" src/bin/m13.rs "$vendor" "$root/$incremental/x11-bands.rs"
    if $reading; then
        python3 "$root/$reading_sources/patch-shell.py" src/bin/m13.rs
        python3 "$root/experiments/i486/rust-renderer/m37/patch-interaction.py" shell src/bin/m13.rs
        python3 "$root/experiments/i486/rust-renderer/m41/patch.py" shell src/bin/m13.rs
        python3 "$root/experiments/i486/rust-renderer/m42/patch.py" shell src/bin/m13.rs
    fi
    cargo clean -p protolith --release --offline --locked --config vendor/cargo-config.toml \
        --target targets/i486-monolith-linux-musl.json -Zjson-target-spec
fi
mkdir -p /tmp/unwindshim
ln -sf "$("$cc" -print-file-name=libgcc_eh.a)" /tmp/unwindshim/libunwind.a
export RUSTFLAGS="-L /tmp/unwindshim -Zunstable-options -Cpanic=immediate-abort"
cargo rustc --release --offline --locked --config vendor/cargo-config.toml --bin m13 \
    --target targets/i486-monolith-linux-musl.json -Zbuild-std=std,panic_abort -Zjson-target-spec -- \
    -C "link-arg=$root/$p/engine-$digest.o" -C link-arg=-Wl,--start-group \
    -C "link-arg=$("$cc" -print-file-name=libm.a)" \
    -C "link-arg=$("$cc" -print-file-name=libc.a)" \
    -C "link-arg=$("$cc" -print-libgcc-file-name)" \
    -C link-arg=-Wl,--end-group
cp "$CARGO_TARGET_DIR/i486-monolith-linux-musl/release/m13" "$root/$p/stele-bitmap"
if "${cross}objdump" -d "$root/$p/stele-bitmap" | grep -E '[[:space:]]cpuid([[:space:]]|$)'; then
    exit 1
fi
