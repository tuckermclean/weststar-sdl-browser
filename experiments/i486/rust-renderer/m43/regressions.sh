#!/usr/bin/env bash
# Run this inside a loopback-only namespace for the CGI and history servers.
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
binary=$(realpath "${1:?CD artifact directory}/weststar")
wiki=$(realpath "${2:?replay directory}/wikipedia-486/index.html")
acid=$(dirname "$binary")/acid2.html
output=$(realpath -m "${3:?results directory}")
mkdir -p "$output"
(cd "$(dirname "$binary")" && sha256sum --strict -c SHA256SUMS)
run() {
    local screen=$1 check=$2 name
    name=$(basename "$check" .py)
    shift 2
    xvfb-run -a -s "-screen 0 $screen -noreset" python3 "$here/$check" \
        "$binary" "$@" "$output/$name" | tee "$output/$name.log"
}
run 800x480x24 m28/test-startup.py
run 1280x900x24 m28/test-browser-controls.py
run 800x480x24 m28/test-render-memory.py
run 800x480x24 m28/test-css-lookahead.py
run 800x480x16 m28/test-scroll.py "$wiki"
run 800x480x24 m35/test-reading.py
run 1600x900x24 m37/test-interaction.py "$acid"
run 800x480x24 m41/test-damage.py
run 800x480x24 m42/test-bounds.py "$acid"
python3 "$here/m43/profile.py" --check "$binary"
python3 "$here/m43/profile.py" --detail -- qemu-i386 -cpu 486 "$binary" \
    --capture "file://$output/test-reading/svg.html" "$output/detail.png" > "$output/detail.jsonl"
python3 "$here/m43/test-profile.py" "$output"
(cd "$(dirname "$binary")" && sha256sum --strict -c SHA256SUMS)
