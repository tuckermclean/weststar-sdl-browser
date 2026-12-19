"""Combine real offline snapshots with independent tests, keeping failures visible."""
import json, shutil, sys
from pathlib import Path
corpus, real, results = map(Path,sys.argv[1:])
pages=json.loads((corpus/"manifest.json").read_text())
rows=[]
for k in ("wikipedia-486","zen-213","zen-214","zen-218"):
    m=real/k/"manifest.json"
    if m.is_file(): rows.append(json.loads(m.read_text()))
    else:rows.append({"id":k,"status":"missing","error":"snapshot process did not finish"})
for r in rows:
    key=r["id"]
    assert key not in {p["id"] for p in pages}
    pages.append(dict(r, real=True))
    if (real/key).is_dir():shutil.copytree(real/key,corpus/key,dirs_exist_ok=True)
    if (real/key/"manifest.json").is_file():
        dest=results/"manifests"/key;dest.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(real/key/"manifest.json",dest/"manifest.json")
(corpus/"manifest.json").write_text(json.dumps(pages,indent=2))
