"""Prepare the exact same static replay for user-mode and all full-system guests."""
import hashlib,json,shutil,sys
from pathlib import Path
import importlib.util
m01=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("c02a_generate",m01.parent/"c02a"/"generate.py")
g=importlib.util.module_from_spec(spec);spec.loader.exec_module(g)
out=Path(sys.argv[1]);real=Path(sys.argv[2]);root=out/"rootfs";corpus=root/"corpus"
corpus.mkdir(parents=True,exist_ok=True)
for sub in ("proc","dev","sys","binaries","tmp"):
    (root/sub).mkdir(exist_ok=True)
(corpus/"oracles").mkdir(exist_ok=True)
g.assets(corpus)
keys=["blank","wikipedia-486","zen-213","zen-214","zen-218","cache-pressure--test","cache-reuse--test"]
(corpus/"blank").mkdir(exist_ok=True)
(corpus/"blank"/"index.html").write_text("<!doctype html><html><head><title>Blank control</title></head><body></body></html>")
rows=[]
for key in keys:
    if key.startswith(("wikipedia","zen")):
        source=real/key
        m=json.loads((source/"manifest.json").read_text()) if (source/"manifest.json").exists() else {}
        if m.get("status")!="ready":
            rows.append(dict(id=key,status="missing",real=True,error=m.get("error","snapshot unavailable")))
            continue
        shutil.copytree(source,corpus/key,dirs_exist_ok=True)
        rows.append(dict(m,id=key,status="ready",real=True))
    else:
        rows.append(dict(id=key,status="ready",real=True))
    folder=corpus/key
    rows[-1]["input_sha256"]=hashlib.sha256((folder/"index.html").read_bytes()).hexdigest()
    rows[-1]["html_bytes"]=(folder/"index.html").stat().st_size
    rows[-1]["css_bytes"]=sum(p.stat().st_size for p in folder.glob("sheet-*.css"))
    rows[-1]["predecoded_asset_bytes"]=sum(p.stat().st_size for p in folder.glob("*.bgra"))
# Source asset manifests are evidence; raw upstream replay bytes stay ephemeral.
(corpus/"manifest.json").write_text(json.dumps(rows,indent=2))
(out/"results").mkdir(exist_ok=True)
(out/"results"/"manifest.json").write_text(json.dumps(rows,indent=2))
# Same exact binary/inputs at every RAM setting; compare legacy and lazy cache.
# All three at 64MiB (old vs fixes isolates layout; fixes vs cache isolates raster).
large=[];small=[]
for r in rows:
    if r["status"]!="ready": continue
    for variant in ("weststar","weststar-fixes","weststar-cache"):
        large.append(f'{r["id"]} {variant} 800 480')
    small.append(f'{r["id"]} weststar-cache 800 480')
(out/"jobs-reference").write_text("\n".join(large)+"\n")
(out/"jobs-budget").write_text("\n".join(small)+"\n")
print("Prepared",sum(r["status"]=="ready" for r in rows),"/",len(rows))
