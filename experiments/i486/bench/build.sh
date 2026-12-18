#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname -- "${BASH_SOURCE[0]}")/../../.."
CROSS=${CROSS_COMPILE:-i486-linux-musl-}
CC=$(command -v "${CROSS}gcc")
[[ $("$CC" -dumpmachine) == i486-*musl* ]]
"$CC" -Os -march=i486 -mtune=i486 -mno-mmx -mno-sse -mno-sse2 -mfpmath=387 -static -no-pie -s experiments/i486/bench/guest-init.c -o out/bench-init
