#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname -- "$0")/../../../.."
root=$PWD
r=experiments/i486/rust-renderer/m13
p=out/m13
mkdir -p "$p/results"
# M11 is the actual frozen C object graph, not the old H01 engine.
bash experiments/i486/rust-renderer/m11/build.sh
d=out/m09
CROSS=${CROSS_COMPILE:-i486-linux-musl-}
CC=$(command -v "${CROSS}gcc")
[[ $("$CC" -dumpmachine) == i486-*musl* ]]
flags=(-Os -march=i486 -mtune=i486 -mno-mmx -mno-sse -mno-sse2 -mfpmath=387 -ffunction-sections -fdata-sections -fno-pie -std=gnu11 -DLEXBOR_STATIC -flto=2)
inc=(-I"$d/src/core" -I"$d/src" -I"$d/src/gfx" -Iout/lexbor-src/source -Iexperiments/i486 -Iout/t01 -include experiments/i486/offline-platform.h)
mapfile -t lex < <(find out/w07e/lexbor-lto -name liblexbor_static.a -type f)
[[ ${#lex[@]} == 1 ]]
objs=()
for n in paint texture layout text anim selection;do objs+=("$d/objects/$n.o");done
# GCC resolves C LTO into a regular ELF relocatable object. Do not pass GCC
# private IR to rustc's LLVM LTO or make a second executable.
"$CC" "${flags[@]}" "${inc[@]}" -c "$r/engine.c" -o "$p/abi.o"
# data: is decoded by the Rust fetcher. If it rejects a data URI, return
# absence rather than invoking the original offline fatal stub.
python3 - <<'PY'
from pathlib import Path
s=Path("out/r00b/boundaries.c").read_text()
old='absent("data URL decode");return FALSE;'
assert s.count(old)==1
Path("out/m13/boundaries.c").write_text(s.replace(old,"return FALSE;"))
PY
"$CC" "${flags[@]}" "${inc[@]}" -c "$p/boundaries.c" -o "$p/boundaries.o"
"$CC" "${flags[@]}" -r -nostdlib -no-pie -flinker-output=nolto-rel \
    "$p/abi.o" "$p/boundaries.o" "${objs[@]}" \
    -Wl,--start-group out/m11/compact-doc.a "${lex[0]}" out/m04b/mmap-gfx.a -Wl,--end-group \
    -o "$p/engine.o"
"${CROSS}nm" -g --defined-only "$p/engine.o" | tee "$p/results/engine.symbols" >/dev/null
for name in open height paint hit close;do grep -E "[[:space:]]m13_$name$" "$p/results/engine.symbols";done
readelf -h "$p/engine.o" | grep ELF32
# Compiler source pins are unchanged. Only the CI checkout is modified.
git config --global --add safe.directory "$root/stele"
test "$(git -C stele rev-parse HEAD)" = b6c7f8bbe3553d831e42b978259e194244d9fa2a
mkdir -p stele/src/bin
python3 "$r/patch-shell.py" experiments/i486/hybrid/stele-weststar.rs "$r/session.rs" stele/src/bin/m13.rs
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
cargo rustc --release --offline --locked --config vendor/cargo-config.toml --bin m13 \
  --target targets/i486-monolith-linux-musl.json -Zbuild-std=std,panic_abort -Zjson-target-spec -- \
  -C "link-arg=$root/$p/engine.o" -C link-arg=-Wl,--start-group \
  -C "link-arg=$LIBM_A" -C "link-arg=$LIBC_A" -C "link-arg=$LIBGCC_A" -C link-arg=-Wl,--end-group \
  -C "link-arg=-Wl,-Map,$root/$p/results/combined.map"
cp target/i486-monolith-linux-musl/release/m13 "$root/$p/stele-weststar"
cd "$root"
cp out/m11/rootfs/binaries/weststar-empty "$p/results/m11-control"
cp stele/src/bin/m13.rs "$p/results/shell-generated.rs"
