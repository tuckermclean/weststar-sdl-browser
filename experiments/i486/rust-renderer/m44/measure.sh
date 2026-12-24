#!/usr/bin/env bash
# Use a new VM per measurement. Reusing a dirty NVR or a suspended guest
# changes boot order and invalidates the cold-launch comparison.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
root=$(realpath "${1:?benchmark directory with emulator and roms}")
iso=$(realpath "${2:?bootable CD}")
ram=${3:?RAM in MiB}
case "$ram" in
    16|32|64) ;;
    *) echo "Use 16, 32 or 64 MiB" >&2; exit 2 ;;
esac
run="m44-${ram}-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$root/reading35"
vm="$root/reading35/vm-$run"
evidence="$root/reading35/evidence-$run"
mkdir "$vm" "$evidence"
if [[ -n ${NVR_SEED:-} ]]; then
    cp -R "$NVR_SEED" "$vm/nvr"
fi
python3 - "$here/../m43/86box.cfg" "$vm/86box.cfg" "$iso" "$ram" <<'PY'
from pathlib import Path
import sys
source, target, iso, ram = sys.argv[1:]
config = Path(source).read_text().replace('mem_size = 16384', f'mem_size = {1024*int(ram)}')
Path(target).write_text(config.replace('../../baseline43/weststar.iso', iso))
PY
echo "Evidence in $evidence"
sha256sum "$iso" "$root/emulator/src/86Box" > "$evidence/SHA256SUMS"
cp "$vm/86box.cfg" "$evidence/initial.cfg"
xvfb-run -a -s '-screen 0 1024x768x24' python3 "$here/guest-486.py" \
    "$root" "$run" /bounds42/weststar 2>&1 | tee "$evidence/serial.log"
grep -q '^M44_OK' "$evidence/serial.log"
