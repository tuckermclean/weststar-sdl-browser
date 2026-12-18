#!/usr/bin/env python3
"""Generate deterministic local resource-free fixtures, shared unchanged."""
from pathlib import Path
import sys
p=Path(sys.argv[1])
p.mkdir(parents=True,exist_ok=True)
base=Path(__file__).resolve().parent.parent/"fixtures"/"w06.html"
(p/"w06.html").write_bytes(base.read_bytes())
style="""html,body { margin:0; padding:0; background:#fff; color:#000; font:16px monospace; line-height:20px; }
main { width:560px; padding:8px; } h1 { font-size:24px; margin:0 0 12px; }
h2 { font-size:20px; margin:12px 0 4px; } p { margin:0 0 8px; }
.note { background:#dceeff; border:2px solid #123456; padding:4px; }
table { border-spacing:0; } td { padding:3px; border:1px solid #444; }
"""
para="A small document engine should render ordinary readable text, preserve whitespace where required, and lay out a paragraph without requesting another resource."
def wrap(body):
    return "<!doctype html><html><head><meta charset='utf-8'><style>"+style+"</style></head><body><main>"+body+"</main></body></html>\n"
(p/"article.html").write_text(wrap("<h1>Document benchmark</h1><p>"+para+"</p><p class='note'>A <b>bold</b> word and an <i>italic</i> word. Caf&eacute; &amp; tea.</p><h2>Another section</h2><p>"+para+"</p><table><tr><td>Alpha</td><td>Beta</td></tr><tr><td>Gamma</td><td>Delta</td></tr></table>"),encoding="utf-8")
(p/"stress.html").write_text(wrap("<h1>Repeated document sections</h1>"+"".join(f"<section><h2>Section {i:03d}</h2><p>{para}</p><p class='note'>Row {i:03d}: <b>bold</b> &amp; ordinary text.</p></section>" for i in range(1,81))),encoding="utf-8")
