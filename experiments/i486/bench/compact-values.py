#!/usr/bin/env python3
"""Round two: ABI-consistent disposable source tree, no upstream edits."""
from pathlib import Path
import shutil,re,sys
d=Path(sys.argv[1]);d.mkdir(parents=True,exist_ok=True)
src=d/"src"
shutil.copytree("src",src,dirs_exist_ok=True)
def replace(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
header=src/"css.h"
s=header.read_text()
for typ,field in [("ns_css_tracks","tracks"),("ns_css_transform","transform"),("ns_css_gradient","gradient")]:
    s,n=re.subn(r"\b"+typ+r"\s+"+field+r";",typ+" *"+field+";",s)
    assert n==1,(typ,field,n)
header.write_text(s)
# All C/header consumers in the copied tree receive consistent member syntax.
# Using [0] preserves member lvalues, address-of and whole-payload assignments.
for p in src.rglob("*"):
    if p.suffix not in (".c",".h"):continue
    t=p.read_text()
    t,n=re.subn(r"((?:->|\.)u\.(?:tracks|transform|gradient))\b",r"\1[0]",t)
    if n:p.write_text(t)
css=src/"css.c";s=css.read_text()
# Allocate only the active large payload; constructor sites are pinned and audited.
def kind(m):
    indent,var,tag=m.groups()
    ty={"TRACKS":"ns_css_tracks","TRANSFORM":"ns_css_transform","GRADIENT":"ns_css_gradient"}[tag]
    return m[0]+"\n"+indent+var+"->u."+tag.lower()+" = g_new0("+ty+", 1);"
s,n=re.subn(r"(?m)^([ \t]*)(\w+)->kind = NS_CSS_V_(TRACKS|TRANSFORM|GRADIENT);$",kind,s)
assert n==8,n
# All three payload types are plain data; no inner heap ownership.
s=replace(s,"/* Drops one reference; at zero frees the value and every layer in its next_layer chain. */",'''static void
w07_payload_free(ns_css_value *v)
{
    switch(v->kind){
    case NS_CSS_V_TRACKS: g_free(v->u.tracks); break;
    case NS_CSS_V_TRANSFORM: g_free(v->u.transform); break;
    case NS_CSS_V_GRADIENT: g_free(v->u.gradient); break;
    default: break;
    }
}
/* Drops one reference; at zero frees the value and every layer in its next_layer chain. */''')
s=replace(s,"        ns_css_value *next = v->next_layer;\n        g_free(v);","        ns_css_value *next = v->next_layer;\n        w07_payload_free(v);\n        g_free(v);")
# Invalid grid syntax previously used direct free; now release payload too.
a=s.index("parse_tracks(const char *text)\n{");b=s.index("/* Tokenizes one grid-template-areas",a)
part=s[a:b];assert part.count("g_free(v);")>=6
s=s[:a]+part.replace("g_free(v);","ns_css_value_free(v);")+s[b:]
# Preserve COW: copying the struct alone would alias the mutable payload.
s=replace(s,"    *copy = *v;\n    copy->ref = 0;",'''    *copy = *v;
    switch(v->kind){
    case NS_CSS_V_TRACKS: copy->u.tracks=g_memdup2(v->u.tracks,sizeof(ns_css_tracks));break;
    case NS_CSS_V_TRANSFORM: copy->u.transform=g_memdup2(v->u.transform,sizeof(ns_css_transform));break;
    case NS_CSS_V_GRADIENT: copy->u.gradient=g_memdup2(v->u.gradient,sizeof(ns_css_gradient));break;
    default:break;
    }
    copy->ref = 0;''')
css.write_text(s)
# One-shot lifetime variant is independent of the representation. The adapter
# does not re-style, re-layout or navigate; release only after the last use.
def lifetime_css(s):
    s=replace(s,"    static ns_css_stylesheet *standard = NULL;\n    static ns_css_stylesheet *quirks = NULL;","")
    s=replace(s,"/* Returns the lazily parsed UA stylesheet, with quirks additions for quirks-mode documents. */","static ns_css_stylesheet *standard = NULL;\nstatic ns_css_stylesheet *quirks = NULL;\n/* Returns the lazily parsed UA stylesheet, with quirks additions for quirks-mode documents. */")
    s+='''
/* One-shot renderer only. No later cascade after this call. */
void w07_release_css_transients(void)
{
    style_memo_clear();
    if(g_decl_sheet_cache)g_hash_table_remove_all(g_decl_sheet_cache);
    ns_css_stylesheet_cache_drop();
    if(g_style_text_memo)g_hash_table_remove_all(g_style_text_memo);
    ns_css_stylesheet_free(standard);standard=NULL;
    ns_css_stylesheet_free(quirks);quirks=NULL;
    while(g_style_pool_n>0)g_free(g_style_pool[--g_style_pool_n]);
}
'''
    return s
def lifetime_layout(s):
    return s+'''
/* One-shot renderer: no future measurement pass. Live boxes untouched. */
void w07_release_layout_transients(void)
{
    if(g_measure_cache)g_hash_table_remove_all(g_measure_cache);
    g_measure_cache_bytes=0;
    while(g_box_pool_n>0)g_free(g_box_pool[--g_box_pool_n]);
}
'''
(d/"css-lifetime.c").write_text(lifetime_css(Path("src/css.c").read_text()))
(d/"layout-lifetime.c").write_text(lifetime_layout(Path("src/layout.c").read_text()))
(d/"css-both.c").write_text(lifetime_css(s))
(d/"layout-both.c").write_text(lifetime_layout((src/"layout.c").read_text()))
r=Path("out/w07e/generated/render-io.c").read_text()
r=replace(r,"#define INPUT_MAX","extern void w07_release_css_transients(void);\nextern void w07_release_layout_transients(void);\n#define INPUT_MAX")
r=replace(r,"    ns_node *doc=ns_html_parse_with_scripting(source,(gssize)len,FALSE);CHECK(doc);",'''    setenv("NS_NO_INCR_RESTYLE","1",1);
    ns_node *doc=ns_html_parse_with_scripting(source,(gssize)len,FALSE);CHECK(doc);
    free(source);source=NULL;
    /* Weststar's own API copies borrowed strings including template trees. */
    ns_node_own_strings_deep(doc);ns_node_attach_backing(doc,NULL,NULL);''')
r=replace(r,"    diagnostics(root,doc);",'''    diagnostics(root,doc);
    /* Release cached author sheets only after their final use. */
    for(guint i=0;i<sheets->len;i++)ns_css_stylesheet_free(g_ptr_array_index(sheets,i));
    g_ptr_array_free(sheets,TRUE);sheets=NULL;
    w07_release_layout_transients();
    w07_release_css_transients();''')
r=replace(r,"    for(guint i=0;i<sheets->len;i++)ns_css_stylesheet_free(g_ptr_array_index(sheets,i));\n    g_ptr_array_free(sheets,TRUE);ns_node_free(doc);ns_css_stylesheet_cache_drop();free(source);","    ns_node_free(doc);ns_css_stylesheet_cache_drop();free(source);")
(d/"render-lifetime.c").write_text(r)
# Detail probes bracket the real UA parser, rule indexing and cascade walk.
def detail(s):
    s=replace(s,"    const ns_css_stylesheet *cached_ua = ua_sheet_for(doc);",'''    extern void w07_phase(const char *);
    w07_phase("author");
    const ns_css_stylesheet *cached_ua = ua_sheet_for(doc);
    w07_phase("ua");''')
    s=replace(s,"    gint64 t_idx = profile ? ns_time_monotonic_us() : 0;","    gint64 t_idx = profile ? ns_time_monotonic_us() : 0;\n    w07_phase(\"index\");")
    s=replace(s,"    cascade_walk(doc, cached_ua, author_sheets, n_sheets, NULL, NULL,","    w07_phase(\"prewalk\");\n    cascade_walk(doc, cached_ua, author_sheets, n_sheets, NULL, NULL,")
    s=replace(s,"    g_ancestor_filter_active = FALSE;\n    g_ancestor_filter_subject = NULL;","    g_ancestor_filter_active = FALSE;\n    g_ancestor_filter_subject = NULL;\n    w07_phase(\"walk\");")
    return s
(d/"css-profile.c").write_text(detail(Path("src/css.c").read_text()))
(d/"css-compact-profile.c").write_text(detail(s))
