"""Inventory all installed browser ELF files and their recursive DT_NEEDED closure."""
import json
import re
import subprocess
import sys
from pathlib import Path

root, output = map(Path, sys.argv[1:3])
target = len(sys.argv) > 3 and sys.argv[3] == "target"
root = root.resolve()

def elf(p):
    try:
        with p.open("rb") as f:
            return f.read(4) == b"\x7fELF"
    except (OSError, IsADirectoryError):
        return False

def row(p):
    return {"path": str(p.relative_to(root)) if p.is_relative_to(root) else str(p), "bytes": p.stat().st_size}

if target:
    # Resolve absolute symlinks within the guest filesystem, never the host.
    def resolve_guest(p):
        for _ in range(32):
            if not p.is_symlink():
                return p
            link = Path(p.readlink())
            p = root / str(link).lstrip("/") if link.is_absolute() else p.parent / link
            p = Path(__import__("os").path.normpath(p))
            if not p.is_relative_to(root):
                raise RuntimeError("target linker symlink escaped root")
        raise RuntimeError("symlink cycle")
    main = root / "usr/bin/dillo"
    app = {main}
    app.update(p for p in (root / "usr/bin").glob("dillo*") if elf(p))
    app.update(p for p in (root / "usr/bin").glob("dpi*") if elf(p))
    app.update(p for p in root.rglob("*.dpi") if elf(p))
    app.update(p for p in root.rglob("dpid") if elf(p))
    libraries = {}
    for dir in ("lib", "usr/lib"):
        for p in (root / dir).glob("*.so*"):
            q = resolve_guest(p)
            if elf(q):
                libraries[p.name] = q
    closure = set(app)
    stack = list(app)
    while stack:
        p = stack.pop()
        dyn = subprocess.check_output(["readelf", "-d", str(p)], text=True)
        prog = subprocess.check_output(["readelf", "-l", str(p)], text=True)
        names = re.findall(r"\(NEEDED\).*?\[([^\]]+)\]", dyn)
        names += [Path(x).name for x in re.findall(r"Requesting program interpreter: ([^\]]+)", prog)]
        for name in names:
            if name not in libraries:
                raise RuntimeError(f"Unresolved target library {name} ({p})")
            q = libraries[name]
            if q not in closure:
                closure.add(q)
                stack.append(q)
else:
    main = root / "bin/dillo"
    app = {p.resolve() for p in root.rglob("*") if p.is_file() and elf(p)}
    closure = set(app)
    for p in sorted(app):
        result = subprocess.run(["ldd", str(p)], capture_output=True, text=True)
        if "not found" in result.stdout:
            raise RuntimeError(result.stdout)
        for l in result.stdout.splitlines():
            match = re.search(r"(?:=>\s*)?(/\S+)\s+\(", l)
            if match:
                closure.add(Path(match.group(1)).resolve())
if main not in app or not elf(main):
    raise RuntimeError(f"Missing browser {main}")
if len(app) < 2:
    raise RuntimeError("Installation misses supporting browser executables")
data = {
    "architecture": "i486 Buildroot" if target else "native x86-64 host",
    "browser_main_bytes": main.stat().st_size,
    "browser_elf_files": [row(p) for p in sorted(app)],
    "browser_elf_bytes": sum(p.stat().st_size for p in app),
    "linked_runtime_files": [row(p) for p in sorted(closure-app)],
    "elf_closure_bytes": sum(p.stat().st_size for p in closure),
    "target_files_bytes": sum(p.stat().st_size for p in root.rglob("*") if p.is_file() and not p.is_symlink()),
    "scope": "All browser ELF and DT_NEEDED libraries; excludes non-ELF browser configuration, fonts, X server, OS, dynamic dlopen plugins and external programs. Full target filesystem counted separately.",
}
output.write_text(json.dumps(data, indent=2))
print(json.dumps({k:v for k,v in data.items() if not isinstance(v,list)}, indent=2))
