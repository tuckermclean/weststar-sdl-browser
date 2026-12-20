"""Add stage markers to generated C02a worker; never modify engine sources."""
import sys
from pathlib import Path
s=Path(sys.argv[1]).read_text()
def replace(old,new):
    global s
    assert s.count(old)==1, (old,s.count(old))
    s=s.replace(old,new)
def after(needle,mark,next_phase):
    replace(needle,needle+f'\n    m02_mark("{mark}",{next_phase});')
replace('#define LIMIT (256u*1024u)', 'extern void m02_mark(const char *,unsigned);\n#define LIMIT (256u*1024u)')
replace('    char *source=readbytes(len);','    m02_mark("start",1);\n    char *source=readbytes(len);')
after('    char *source=readbytes(len);','input',2)
after('    ns_node *doc=ns_html_parse_with_scripting(source,len,FALSE);CHECK(doc);','html_parse',3)
after('    free(source);ns_node_own_strings_deep(doc);ns_node_attach_backing(doc,NULL,NULL);','dom_ownership',4)
replace('    GPtrArray *sheets=g_ptr_array_new();collect(doc,sheets);','    m02_mark("setup",5);\n    GPtrArray *sheets=g_ptr_array_new();collect(doc,sheets);')
after('    GPtrArray *sheets=g_ptr_array_new();collect(doc,sheets);','stylesheet_parse',6)
after('    ns_css_relayout_leave();','cascade',7)
after('    if(scroll>doc_h-h)scroll=doc_h-h;','layout',8)
after('    w07_release_layout_transients();w07_release_css_transients();','release',9)
after('        gfx_set_source_rgb(g,1,1,1);gfx_paint(g);','surface',10)
after('        ns_paint(g,root,NULL);CHECK(gfx_status(g)==GFX_STATUS_SUCCESS);','paint',11)
after('    CHECK(!fflush(stdout));\n    ns_box_free(root);g_hash_table_destroy(styles);ns_node_free(doc);ns_css_stylesheet_cache_drop();','cleanup',13)
replace('    ns_box_free(root);g_hash_table_destroy(styles);','    m02_mark("output",12);\n    ns_box_free(root);g_hash_table_destroy(styles);')
Path(sys.argv[2]).write_text(s)
