#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
cd "$(dirname -- "${BASH_SOURCE[0]}")/../.."
exec > >(tee out/bitmap-build.log) 2>&1
CROSS=${CROSS_COMPILE:-i486-linux-musl-}
CC=$(command -v "${CROSS}gcc")
STRIP=$(command -v "${CROSS}strip")
[[ $("$CC" -dumpmachine) == i486-*musl* ]]
flags=(-Os -march=i486 -mtune=i486 -mno-mmx -mno-sse -mno-sse2 -mfpmath=387 -ffunction-sections -fdata-sections -fno-pie -std=gnu11 -Isrc -Isrc/gfx)
"$CC" "${flags[@]}" -Wall -Wextra -c experiments/i486/bitmap-text.c -o out/bitmap-text.o
"$CC" "${flags[@]}" -static -no-pie experiments/i486/bitmap-probe.c out/bitmap-text.o out/libweststar-gfx.a -lm -Wl,--gc-sections,-Map,out/bitmap.map -o out/bitmap.unstripped
"$STRIP" --strip-all -o out/bitmap.bin out/bitmap.unstripped

"$CC" "${flags[@]}" -static -no-pie experiments/i486/bitmap-ranges-probe.c out/bitmap-text.o out/libweststar-gfx.a -lm -Wl,--gc-sections,-Map,out/bitmap-ranges.map -o out/bitmap-ranges.unstripped
"$STRIP" --strip-all -o out/bitmap-ranges.bin out/bitmap-ranges.unstripped
