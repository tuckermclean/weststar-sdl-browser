#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
root=$PWD
mkdir -p stele/src/bin out/hybrid
cp experiments/i486/hybrid/stele-weststar.rs stele/src/bin/stele-weststar.rs
cd stele
git config --global --add safe.directory "$PWD"
test "$(git rev-parse HEAD)" = b6c7f8bbe3553d831e42b978259e194244d9fa2a
bash ci/vendor.sh
GCC_EH="$(${CROSS_COMPILE}gcc -print-file-name=libgcc_eh.a)"
mkdir -p /tmp/unwindshim
ln -sf "$GCC_EH" /tmp/unwindshim/libunwind.a
export RUSTFLAGS="-L /tmp/unwindshim -Zunstable-options -Cpanic=immediate-abort"
cargo build --release --offline --locked --config vendor/cargo-config.toml --bin stele-weststar \
  --target targets/i486-monolith-linux-musl.json -Zbuild-std=std,panic_abort -Zjson-target-spec
cp target/i486-monolith-linux-musl/release/stele-weststar "$root/out/hybrid/stele-weststar"
