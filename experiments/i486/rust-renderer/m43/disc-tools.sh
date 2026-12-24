#!/usr/bin/env bash
# Unpack the baseline ISO/SquashFS tools without changing the system packages.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
cache=$(realpath -m "${1:?tool cache directory}")
[[ $(uname -m) == x86_64 ]]
mkdir -p "$cache"
cd "$cache"
while read -r digest path; do
    deb=${path##*/}
    if [[ ! -e $deb ]]; then
        curl -fsSL --retry 3 "https://deb.debian.org/debian/pool/main/$path" -o "$deb.part"
        mv "$deb.part" "$deb"
    fi
    echo "$digest  $deb" | sha256sum --strict -c - >&2
    dpkg-deb -x "$deb" "$cache/tools"
done < "$here/disc-packages"
