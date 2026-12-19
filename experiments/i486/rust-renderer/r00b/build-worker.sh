#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname -- "$0")/../../../.."
r=experiments/i486/rust-renderer/r00b
# Build the proven configuration without modifying the original worker.
bash experiments/i486/hybrid/build-worker.sh
d=out/w07e2
mkdir -p out/r00b
python3 - "$r" <<'PY'
from pathlib import Path
import sys
r=Path(sys.argv[1]);out=Path("out/r00b")
s=Path("experiments/i486/hybrid/worker.c").read_text()
needle="ns_layout_build(doc,styles,w,NULL,0,0,NULL,NULL)"
assert s.count(needle)==1
s=s.replace('#include "paint.h"','#include "paint.h"\n#include "image.h"\nextern ns_image_cache *r00b_cache(void);')
s=s.replace(needle,"ns_layout_build(doc,styles,w,NULL,0,0,r00b_cache(),NULL)")
(out/"worker.c").write_text(s)
s=Path("experiments/i486/layout-boundaries.c").read_text()
for name in ["ns_image_cache_begin_generation","ns_image_cache_collect","ns_image_cache_peek","ns_image_cache_insert_encoded"]:
    lines=s.splitlines(True);hits=[l for l in lines if name+"(" in l];assert len(hits)==1
    s=s.replace(hits[0],"")
(out/"boundaries.c").write_text(s)
PY
CROSS=${CROSS_COMPILE:-i486-linux-musl-}
CC=$(command -v "${CROSS}gcc")
STRIP=$(command -v "${CROSS}strip")
flags=(-Os -flto=2 -march=i486 -mtune=i486 -mno-mmx -mno-sse -mno-sse2 -mfpmath=387 -ffunction-sections -fdata-sections -fno-pie -std=gnu11 -DLEXBOR_STATIC)
inc=(-I"$d/src/core" -I"$d/src" -I"$d/src/gfx" -Iout/lexbor-src/source -include experiments/i486/offline-platform.h)
mapfile -t lex < <(find out/w07e/lexbor-lto -name liblexbor_static.a -type f)
[[ ${#lex[@]} == 1 ]]
objs=("$d/both/layout.o")
for n in paint texture anim selection;do objs+=("$d/compact/$n.o");done
"$CC" "${flags[@]}" "${inc[@]}" -static -no-pie out/r00b/worker.c out/r00b/boundaries.c "$r/cache.c" "${objs[@]}" "$d/compact/bitmap-glyph.o" -Wl,--start-group "$d/both-doc.a" "${lex[0]}" out/w07e/lto-glyph-gfx.a -Wl,--end-group -lm -Wl,--gc-sections,-Map,out/r00b/worker.map -o out/r00b/worker.unstripped
"$STRIP" --strip-all -o out/r00b/weststar-worker out/r00b/worker.unstripped
