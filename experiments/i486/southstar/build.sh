#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
root=$PWD; mode=${1:?parser or cascade}
case "$mode" in parser|cascade);;*)exit 2;;esac
d=$root/experiments/i486/southstar
ev=$root/out/s01/evidence
src=$root/out/s01/src-$mode
mkdir -p "$ev" "$src" "$root/out/s01/native"
git config --global --add safe.directory "$root/southstar"
test "$(git -C southstar rev-parse HEAD)" = 57993309651f6f57930274555ff85f6f0fda8190
git -C southstar archive HEAD | tar -x -C "$src"
python3 "$d/prepare.py" "$src" "$mode" "$ev"
# Capture upstream patch provenance, including prep scripts and manifest.
git -C southstar rev-parse HEAD > "$ev/southstar.commit"
sha256sum "$d/"*.rs "$d/"*.py "$d/"*.c "$d/"*.json > "$ev/experiment.sha256"

# The July Monolith Rust nightly predates Southstar's MSRV. Pin a newer
# nightly, reuse precisely the same target CPU, cross GCC, libc and builder.
toolchain=nightly-2026-12-13
# Match the Monolith Dockerfile's rustup installation, not root's default.
export CARGO_HOME=/opt/cargo RUSTUP_HOME=/opt/rustup
export PATH="$CARGO_HOME/bin:$PATH"
rustup toolchain install "$toolchain" --profile minimal --component rust-src --no-self-update
rustc +"$toolchain" --version | tee "$ev/rustc-version.txt"
cross=${CROSS_COMPILE:-i486-linux-musl-}
"$cross"gcc --version | head -n1
mkdir -p "$ev/$mode-native" /tmp/unwindshim
gcc_eh=$("$cross"gcc -print-file-name=libgcc_eh.a)
ln -sf "$gcc_eh" /tmp/unwindshim/libunwind.a
if [[ $mode == cascade ]];then
  "$cross"gcc -std=gnu11 -Os -march=i486 -mtune=i486 -mno-mmx -mno-sse -mno-sse2 -ffunction-sections -fdata-sections -c "$d/glib_compat.c" -o "$ev/$mode-native/glib_compat.o"
  "$cross"ar rcs "$ev/$mode-native/libs01_glib_compat.a" "$ev/$mode-native/glib_compat.o"
fi
cd "$src"
export CARGO_TARGET_DIR="$root/out/s01/target-$mode"
export CARGO_TARGET_I486_MONOLITH_LINUX_MUSL_LINKER="$cross"gcc
export CARGO_TARGET_I486_MONOLITH_LINUX_MUSL_RUSTFLAGS="-L /tmp/unwindshim -L native=$ev/$mode-native"
# Root lockfile from the pinned upstream snapshot is reused and pruned by
# Cargo when adding the two local probe packages; record the effective lock.
target=$d/i486-monolith-linux-musl.json
cargo +"$toolchain" rustc -j2 --release -p "s01-$mode" --bin "s01-$mode" --target "$target" \
  -Zbuild-std=std,panic_abort -Zjson-target-spec -- -C "link-arg=-Wl,-Map=$ev/$mode.map"
cp Cargo.lock "$ev/$mode.Cargo.lock"
cargo +"$toolchain" tree --locked -p "s01-$mode" -e normal,build --target "$target" -Zjson-target-spec > "$ev/$mode.cargo-tree.txt"
if grep -Ei 'southstar-(js-engine|js-runtime|cairo|text|font|gtk|net|http|video|audio-helper|paint|webgl|webgpu)|southstar-boa|boa_engine' "$ev/$mode.cargo-tree.txt";then
  echo "S01 forbidden crate reached";exit 1
fi
bin="$CARGO_TARGET_DIR/i486-monolith-linux-musl/release/s01-$mode"
"$cross"nm --defined-only "$bin" > "$ev/$mode.symbols"
if grep -E '[[:space:]](hb_|FT_|Fc[A-Z]|fribidi_|SDL_|JS_|cairo_|pango_|gtk_|g_main_loop_|wasm_runtime_)' "$ev/$mode.symbols";then echo "forbidden native symbol";exit 1;fi
if grep -Ei 'lib(harfbuzz|freetype|fontconfig|fribidi|SDL|quickjs|cairo|pango|gtk|wamr|glib-2\.0)' "$ev/$mode.map";then echo "forbidden native library";exit 1;fi
cp "$bin" "$root/out/s01/native/s01-$mode"
"$cross"strip --strip-all "$root/out/s01/native/s01-$mode"
out="$root/out/s01/native/s01-$mode"
file "$out";readelf -h "$out" | grep 'ELF32';readelf -h "$out" | grep 'Intel 80386'
if readelf -l "$out" | grep -q INTERP;then exit 1;fi
if readelf -d "$out" | grep -q NEEDED;then exit 1;fi
stat -c '%s %n' "$out" | tee "$ev/$mode.size.txt"
sha256sum "$out" > "$ev/$mode.sha256"
# Dynamic toolchain's metadata is not an ISA proof. Disassemble and keep a
# report, then separately validate actual execution on -cpu 486.
"$cross"objdump -d "$out" > "$ev/$mode.disassembly"
if grep -Ei '\b(cmpxchg8b|cmov[a-z]+|[a-z0-9]+[[:space:]]+%xmm[0-9]+|[a-z0-9]+[[:space:]]+%mm[0-9]+)\b' "$ev/$mode.disassembly" > "$ev/$mode.isa-suspects.txt";then
  echo "Review possible post-486 instructions (disassembly can include embedded data)."
fi
