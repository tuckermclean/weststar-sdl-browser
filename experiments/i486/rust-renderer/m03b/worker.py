"""Move only one-shot release calls in a disposable M03 worker.
'author' frees author rules and indexes; 'all' also moves the existing CSS
cache/UA release to before layout. The normal late cleanup remains for any
new CSS transients produced by layout; no restyle follows an early release.
"""
from pathlib import Path
import sys
src,dest,mode=sys.argv[1:4]
if mode not in ("control","author","all"):
    raise ValueError(mode)
s=Path(src).read_text()
def rep(a,b):
    global s
    if s.count(a)!=1:raise RuntimeError(f"expected one anchor, found {s.count(a)}: {a}")
    s=s.replace(a,b)
release="    for(guint i=0;i<sheets->len;i++)ns_css_stylesheet_free(g_ptr_array_index(sheets,i));\n    g_ptr_array_free(sheets,TRUE);"
# Anchor on the exact existing teardown and cascade/layout boundary.
if mode!="control":
    rep(release,"")
instrumented='m02_mark("cascade",7);' in s
anchor='    m02_mark("cascade",7);' if instrumented else '    ns_css_relayout_leave();'
parts=[anchor]
if mode!="control":parts.append(release+"sheets=NULL;")
if instrumented:parts.append('    m02_mark("after_author",7);')
if mode=="all":parts.append('    w07_release_css_transients();')
if instrumented:parts.append('    m02_mark("after_css",7);')
rep(anchor,"\n".join(parts))
Path(dest).write_text(s)
