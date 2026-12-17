#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
cd "$(dirname -- "${BASH_SOURCE[0]}")/../.."
forbidden='[[:space:]](hb_|FT_|Fc[A-Z]|fribidi_|SDL_|JS_|cairo_|pango_|gtk_|wasm_runtime_|curl_|sqlite3_)'
result=0
if (($# == 0)); then set -- dom cascade; fi
for n in "$@"; do
 f=out/$n.bin
 bash -euxo pipefail -s -- "$n" "$f" "$forbidden" > "out/$n.audit.log" 2>&1 <<'INNER' || result=1
 n=$1; f=$2; forbidden=$3
 readelf -h "$f" > out/$n.elf
 grep -E 'Class:.*ELF32' out/$n.elf
 grep -E 'Machine:.*Intel 80386' out/$n.elf
 readelf -l "$f" > out/$n.segments
 readelf -d "$f" > out/$n.dynamic
 if grep -q INTERP out/$n.segments || grep -q NEEDED out/$n.dynamic; then exit 1; fi
 nm out/$n.unstripped > out/$n.symbols
 if grep -E "$forbidden" out/$n.symbols; then exit 1; fi
 if grep -Ei 'lib(harfbuzz|freetype|fontconfig|fribidi|SDL|quickjs|cairo|pango|gtk|wamr|glib|curl|sqlite)' out/$n.map; then exit 1; fi
 size=$(stat -c %s "$f")
 echo "$n bytes=$size"
 if ((size>2000000)); then echo "ABOVE Stele hard size ceiling (diagnostic at this stage)"; fi
 timeout 60 qemu-i386 -cpu 486 "$f"
INNER
 cat "out/$n.audit.log"
done
exit "$result"
