#!/usr/bin/env bash
# Cache the two immutable upstream images once. Stop on any input drift.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "${1:?input cache directory}"
cd "$1"
if [[ ! -e monolith.iso ]]; then
    curl --fail --location --retry 3 --output monolith.iso.part \
        https://github.com/tuckermclean/themonolith/releases/download/v0.2.0-alpha2/themonolith-0.2.0-alpha2.iso
    mv monolith.iso.part monolith.iso
fi
if [[ ! -e guest.ext2 ]]; then
    gh run download 50819844134 --repo tuckermclean/weststar-sdl-browser \
        --name m12-i486-boot-inputs --dir replay
    mv replay/target/guest.ext2 guest.ext2
fi
sha256sum --strict -c "$here/inputs.sha256"
