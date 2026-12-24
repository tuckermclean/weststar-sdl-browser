#!/usr/bin/env bash
# Source-only reading build. No dependency on a previous Weststar executable.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
here=experiments/i486/rust-renderer
builder=ghcr.io/tuckermclean/monolith-builder@sha256:c8978fe3b56cf6ec1714b1b878997c7082cbf9786caa2b8cbcdbd986169c0daf
revision=b6c7f8bbe3553d831e42b978259e194244d9fa2a
[[ ! -e out && ! -e stele ]] || { echo "Use a clean checkout without out/ or stele/" >&2; exit 2; }
git diff --quiet HEAD -- || { echo "Commit source edits before building the baseline." >&2; exit 2; }
git init -q stele
git -C stele fetch -q --depth=1 "${STELE_ORIGIN:-https://github.com/tuckermclean/stele-browser.git}" "$revision"
git -C stele checkout -q --detach FETCH_HEAD
mkdir -p out/t01 out/m25/results out/i486-cd
python3 "$here/t01/generate-fonts.py" out/t01
python3 "$here/m13a2/bitmap-import.py" out/m25/fonts
docker run --rm -v "$PWD:/work" -w /work "$builder" bash -ec '
    bash "$1/m23/build.sh" --m25
    bash "$1/m27/build-tuned.sh" --reading
' _ "$here"
install -m 755 out/m35/stele-bitmap out/i486-cd/weststar
install -m 644 stele/fixtures/acid2.html out/i486-cd/
git rev-parse HEAD > out/i486-cd/SOURCE_COMMIT
(cd out/i486-cd && sha256sum weststar acid2.html | tee SHA256SUMS)
