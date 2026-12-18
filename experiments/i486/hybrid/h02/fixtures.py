#!/usr/bin/env python3
"""Identical local pages, no image or network work. Markers enforce visible output."""
from pathlib import Path
import shutil, subprocess, sys
out=Path(sys.argv[1]);out.mkdir(parents=True, exist_ok=True)
root=Path(__file__).resolve().parents[2]
subprocess.run([sys.executable, str(root/"bench/corpus.py"), str(out)], check=True)
shutil.copyfile(root/"hybrid/fixtures/page.html", out/"simple.html")
shutil.copyfile(root/"hybrid/fixtures/theme.css", out/"theme.css")
shutil.copyfile(root/"hybrid/fixtures/next.html", out/"next.html")
for name in ("article","stress"):
    p=out/(name+".html")
    html=p.read_text()
    assert html.count("<main>")==html.count("</main>")==1
    html=html.replace("<main>",'<main><div style="width:240px;height:100px;background:#0077cc"></div>',1)
    html=html.replace("</main>",'<div style="height:600px"></div><div style="width:240px;height:100px;background:#f5a623"></div></main>',1)
    p.write_text(html)
