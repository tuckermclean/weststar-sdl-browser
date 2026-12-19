#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname -- "$0")/../../../.."
r=experiments/i486/rust-renderer/c02
bash experiments/i486/rust-renderer/t01/build-worker.sh
mkdir -p out/c02
python3 - <<'PYSCRIPT'
from pathlib import Path
s=Path("out/r00b/worker.c").read_text()
needle="    double bottom=ns_box_max_bottom(root,h);"
assert s.count(needle)==1
s=s.replace(needle,"    extern void c02_trace(const ns_node *, GHashTable *, const ns_box *);\n    c02_trace(doc,styles,root);\n"+needle)
Path("out/c02/worker.c").write_text(s)
PYSCRIPT
d=out/w07e2
mkdir -p out/t01
test -f out/t01/atlas.h
CROSS=${CROSS_COMPILE:-i486-linux-musl-}
CC=$(command -v "${CROSS}gcc")
STRIP=$(command -v "${CROSS}strip")
flags=(-Os -flto=2 -march=i486 -mtune=i486 -mno-mmx -mno-sse -mno-sse2 -mfpmath=387 -ffunction-sections -fdata-sections -fno-pie -std=gnu11 -DLEXBOR_STATIC)
inc=(-I"$d/src/core" -I"$d/src" -I"$d/src/gfx" -Iout/lexbor-src/source -Iexperiments/i486 -Iout/t01 -include experiments/i486/offline-platform.h)
mapfile -t lex < <(find out/w07e/lexbor-lto -name liblexbor_static.a -type f)
[[ ${#lex[@]} == 1 ]]
objs=("$d/both/layout.o")
for n in paint texture anim selection;do objs+=("$d/compact/$n.o");done
"$CC" "${flags[@]}" "${inc[@]}" -static -no-pie out/c02/worker.c "$r/trace.c" out/r00b/boundaries.c experiments/i486/rust-renderer/r00b/cache.c "${objs[@]}" out/t01/text.o -Wl,--start-group "$d/both-doc.a" "${lex[0]}" out/w07e/lto-glyph-gfx.a -Wl,--end-group -lm -Wl,--gc-sections,-Map,out/c02/trace.map -o out/c02/trace.unstripped
"$STRIP" --strip-all -o out/c02/weststar-trace out/c02/trace.unstripped
