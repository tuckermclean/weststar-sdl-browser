#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../../.."
root=$PWD
d=$root/experiments/i486/hybrid/h02
mkdir -p out/h02
git config --global --add safe.directory "$root/stele"
cp "$d/common.rs" stele/src/h02-common.rs
# Discard any H01 source copy and use the pinned, unmodified Stele main.
git -C stele show HEAD:src/main.rs > stele/src/main.rs
cp experiments/i486/hybrid/stele-weststar.rs stele/src/bin/stele-weststar.rs
python3 - "$d" <<'PY'
from pathlib import Path
import sys
d=Path(sys.argv[1])
for path, extra, hook in [
    ("stele/src/main.rs","control.rs","fn main() {"),
    ("stele/src/bin/stele-weststar.rs","hybrid.rs","fn main(){")]:
    p=Path(path); s=p.read_text()
    assert s.count(hook)==1
    inject='''\n    if std::env::args().nth(1).as_deref() == Some("--h02-fb") {
        let source = std::env::args().nth(2).expect("H02 fixture path");
        if let Err(e) = h02_benchmark(&source) {
            eprintln!("H02_ERROR {}", e);
            std::process::exit(1);
        }
        return;
    }
'''
    p.write_text(s.replace(hook, hook+inject,1)+"\n"+(d/extra).read_text())
PY
cd stele
git config --global --add safe.directory "$PWD"
test "$(git rev-parse HEAD)" = b6c7f8bbe3553d831e42b978259e194244d9fa2a
GCC_EH="$("${CROSS_COMPILE}gcc" -print-file-name=libgcc_eh.a)"
mkdir -p /tmp/unwindshim
ln -sf "$GCC_EH" /tmp/unwindshim/libunwind.a
export RUSTFLAGS="-L /tmp/unwindshim -Zunstable-options -Cpanic=immediate-abort"
cargo build --release --offline --locked --config vendor/cargo-config.toml --bin stele --bin stele-weststar \
    --target targets/i486-monolith-linux-musl.json -Zbuild-std=std,panic_abort -Zjson-target-spec
cp target/i486-monolith-linux-musl/release/stele "$root/out/h02/stele-control"
cp target/i486-monolith-linux-musl/release/stele-weststar "$root/out/h02/stele-weststar"
cd "$root"
"${CROSS_COMPILE}gcc" -Os -march=i486 -mtune=i486 -mno-mmx -mno-sse -mno-sse2 -static -no-pie -s "$d/init.c" -o out/h02/h02-init
