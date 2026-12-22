"""Select portable image decoders for processors without CPUID."""
import hashlib
import json
from pathlib import Path


def replace(path, before, after):
    source = path.read_text()
    if source.count(before) != 1:
        raise SystemExit(f"{path}: expected exactly one match for {before!r}")
    path.write_text(source.replace(before, after))


# jpeg-decoder exposes its scalar implementation through a Cargo feature.
replace(
    Path("Cargo.toml"),
    'jpeg-decoder = { version = "0.3", default-features = false }',
    'jpeg-decoder = { version = "0.3", default-features = false, features = ["platform_independent"] }',
)

# fdeflate is the only dependency that enables simd-adler32's "std"
# feature. Keeping only "const-generics" selects its scalar checksum on
# i486 and preserves the existing Adler-32 verification in the PNG decoder.
fdeflate = Path("vendor/fdeflate-0.3.7")
manifest = fdeflate / "Cargo.toml"
replace(
    manifest,
    '[dependencies.simd-adler32]\nversion = "0.3.4"\n',
    '[dependencies.simd-adler32]\nversion = "0.3.4"\n'
    'default-features = false\nfeatures = ["const-generics"]\n',
)
checksum_file = fdeflate / ".cargo-checksum.json"
checksums = json.loads(checksum_file.read_text())
checksums["files"]["Cargo.toml"] = hashlib.sha256(manifest.read_bytes()).hexdigest()
checksum_file.write_text(json.dumps(checksums, separators=(",", ":")) + "\n")
