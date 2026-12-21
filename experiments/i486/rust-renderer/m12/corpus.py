"""Expose only ordinary replay inputs; record their exact hashes."""
import hashlib
import json
import shutil
import sys
from pathlib import Path

source, dest, results = map(Path, sys.argv[1:])
dest.mkdir(parents=True, exist_ok=True)
results.mkdir(parents=True, exist_ok=True)
cases = ("wikipedia-486", "zen-214")
manifest = []
for case in cases:
    folder = source / case
    m = json.loads((folder / "manifest.json").read_text())
    if m["status"] != "ready":
        raise SystemExit(f"Missing real fixture: {case}: {m}")
    target = dest / case
    target.mkdir(exist_ok=True)
    for p in sorted(folder.iterdir()):
        if p.is_file() and (p.name == "index.html" or p.name.startswith(("asset-", "sheet-"))) and p.suffix != ".bgra":
            shutil.copyfile(p, target / p.name)
    if not (target / "index.html").exists():
        raise SystemExit(f"No HTML for {case}")
    manifest.append({"id": case, "source_manifest": m})
for case, html in {
    "blank": '<!doctype html><html><body style="background:white"></body></html>',
    "simple": '<!doctype html><html><head><style>body{background:#fff;color:#222}h1{color:#135a8a}p{margin:30px 0}</style></head><body><h1>486 browser benchmark</h1>' + '<p>Text, links and normal flow. <a href="#end">Jump</a></p>' * 35 + '<p id="end">End of document.</p></body></html>',
    "flex-grid": '<!doctype html><html><head><style>body{margin:0;font:16px sans-serif}.grid{display:grid;grid-template-columns:1fr 2fr;gap:20px;padding:20px}.grid div{background:#136b53;color:white;padding:20px}.flex{display:flex;justify-content:space-between;background:#efc970;padding:20px}</style></head><body><h1>Modern document layout</h1><div class="grid"><div>Sidebar</div><div>Article</div></div><div class="flex"><b>Left</b><b>Right</b></div>' + '<p>Readable even without JavaScript.</p>' * 40 + '</body></html>',
}.items():
    target = dest / case
    target.mkdir(exist_ok=True)
    (target / "index.html").write_text(html)
    manifest.append({"id": case, "synthetic": True})
for m in manifest:
    m["files"] = [{"name": p.name, "bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted((dest / m["id"]).iterdir())]
(results / "corpus.json").write_text(json.dumps(manifest, indent=2))
print("M12_CORPUS_OK", [(m["id"], len(m["files"])) for m in manifest])
