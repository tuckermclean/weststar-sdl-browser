"""Add the pinned WebP decoder to the generated Stele checkout."""
from pathlib import Path
import shutil
import sys

root = Path(sys.argv[1])
registry = "registry+https://github.com/rust-lang/crates.io-index"


def replace(source, old, new):
    if source.count(old) != 1:
        raise SystemExit(f"Expected one occurrence of {old!r}")
    return source.replace(old, new)


def package(name, version, checksum, dependency_lines=""):
    return (
        f'[[package]]\nname = "{name}"\nversion = "{version}"\nsource = "{registry}"\n'
        f'checksum = "{checksum}"\n{dependency_lines}\n'
    )


manifest = root / "Cargo.toml"
manifest.write_text(replace(manifest.read_text(), 'png = "0.17"\n',
                            'png = "0.17"\nimage-webp = "=0.2.4"\n'))
lock = root / "Cargo.lock"
text = lock.read_text()
for next_package, new_package in (
    ("cfg-if", package("byteorder-lite", "0.1.0", "8f1fe948ff07f4bd06c30984e69f5b4899c516a3ef74f34df92a2df2ab535495")),
    ("jpeg-decoder", package("image-webp", "0.2.4", "525e9ff3e1a4be2fbea1fdf0e98686a6d98b4d8f937e1bf7402245af1909e8c3",
                              'dependencies = [\n "byteorder-lite",\n "quick-error",\n]\n')),
    ("quote", package("quick-error", "2.0.1", "a993555f31e5a609f617c12db6250dedcac1b0a85076912c436e6fc9b2c8e6a3")),
):
    anchor = f'[[package]]\nname = "{next_package}"\n'
    text = replace(text, anchor, new_package + anchor)
text = replace(text, ' "gif",\n "jpeg-decoder",\n', ' "gif",\n "image-webp",\n "jpeg-decoder",\n')
lock.write_text(text)

module = root / "src/img/mod.rs"
text = module.read_text()
text = replace(text, 'pub mod png;', 'pub mod png;\nmod webp;')
text = replace(text, '    Png,\n}', '    Png,\n    Webp,\n}')
text = replace(text, '        Some(ImageFormat::Png)\n', '''        Some(ImageFormat::Png)
    } else if webp::is_webp(bytes) {
        Some(ImageFormat::Webp)
''')
text = replace(text, '        ImageFormat::Png => png::PngDecoder.decode(bytes),',
               '        ImageFormat::Png => png::PngDecoder.decode(bytes),\n'
               '        ImageFormat::Webp => webp::WebpDecoder.decode(bytes),')
text = replace(text, '            "image/png" => Some(ImageFormat::Png),',
               '            "image/png" => Some(ImageFormat::Png),\n'
               '            "image/webp" => Some(ImageFormat::Webp),')
module.write_text(text)
shutil.copyfile(Path(__file__).with_name("webp.rs"), module.with_name("webp.rs"))
