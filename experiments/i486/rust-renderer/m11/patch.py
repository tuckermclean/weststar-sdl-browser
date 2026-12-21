"""Generate independent CSS siblings from the exact M09 CSS translation unit."""
from pathlib import Path
import sys
src,dst=map(Path,sys.argv[1:3])
s=src.read_text()
mode=sys.argv[3]
assert mode in ("control","compact")
here=Path(__file__).parent
def rep(a,b):
    global s
    assert s.count(a)==1,(a,s.count(a))
    s=s.replace(a,b,1)
# Four real, read-only empty headers, shared only by absent selector fields.
# Keep the original non-NULL API and correct element sizes/clear functions.
a=s.index("static ns_css_simple *\nns_css_simple_new(void)")
b=s.index("static void\nns_css_selector_free",a)
if mode=="compact":
    s=s[:a]+(here/"compact.inc").read_text()+"\n"+s[b:]
    s=s.replace("g_ptr_array_add(cmp->classes, cls);",
                "m11_ensure_classes(cmp);\n                    g_ptr_array_add(cmp->classes, cls);")
    s=s.replace("g_array_append_val(cmp->pseudos, pc);",
                "m11_ensure_pseudos(cmp);\n                        g_array_append_val(cmp->pseudos, pc);")
    s=s.replace("g_array_append_val(cmp->attrs, ap);",
                "m11_ensure_attrs(cmp);\n                g_array_append_val(cmp->attrs, ap);")
    assert s.count("m11_ensure_classes(cmp);")==s.count("m11_ensure_pseudos(cmp);")==s.count("m11_ensure_attrs(cmp);")==1
else:
    # Probe/count code can exercise both representations.
    rep("    return s;\n}\n\nstatic void\nns_css_simple_free", "    M11_NEW(s);\n    return s;\n}\n\nstatic void\nns_css_simple_free")
    rep("ns_css_simple_free(ns_css_simple *s)\n{\n    if (!s) return;", "ns_css_simple_free(ns_css_simple *s)\n{\n    if (!s) return;\n    M11_FREE(s);")
# Only these three parser sites mutate members; assert there are no additional
# collection mutators using these four fields.
import re
for member,fn in (("classes","g_ptr_array_add"),("class_lens","g_array_append_val"),("attrs","g_array_append_val"),("pseudos","g_array_append_val")):
    assert len(re.findall(r"\b"+fn+r"\(cmp->"+member+r",",s))==1
for expr in ("g_ptr_array_add(cmp->classes, cls);","g_array_append_val(cmp->pseudos, pc);","g_array_append_val(cmp->attrs, ap);"):
    member=re.search(r"cmp->(\w+)",expr)[1]
    rep(expr,f"M11_PUSH(cmp,{member}); "+expr)
a=s.index("static ns_css_simple *\nns_css_simple_new(void)") if mode=="control" else s.index("/* M11 immutable shared empty collections")
s=s[:a]+("#define M11_COMPACT 1\n" if mode=="compact" else "#define M11_COMPACT 0\n")+(here/"stats.inc").read_text()+"\n"+s[a:]
s+="\n"+(here/"probe.inc").read_text()
dst.write_text(s)
