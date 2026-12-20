"""Audit generated M04 persistent worker; no mutations until caller sends QUIT."""
from pathlib import Path
from plan import SCROLLS
import sys,re
src,dst=sys.argv[1:3]
s=Path(src).read_text()
def rep(a,b):
    global s
    if s.count(a)!=1:raise RuntimeError(f"anchor count {s.count(a)}: {a}")
    s=s.replace(a,b)
rep('extern void m02_mark(const char *,unsigned);','''extern void m02_mark(const char *,unsigned);
extern void m05_census(const char *,const ns_node *,ns_box *,GHashTable *);
extern void m05_drop_paint_layouts(ns_box *);''')
rep('    m02_mark("release",9);','    m05_census("release",doc,root,styles);\n    m02_mark("release",10);')
# Profile only at quiescent frame boundaries, not every band. Strip geometry,
# image mappings, stream protocol, and the original paint loop are untouched.
for a in ['            fprintf(stderr,"M03C_BAND top=%d rows=%d bytes=%zu\\n",top,rows,(size_t)w*rows*4);\n',
          '            m02_mark("surface",10);\n','            m02_mark("paint",11);\n',
          '            m02_mark("band_release",11);\n']:
    rep(a,'')
rep('        m02_mark("idle",11);',f'''        if(frame==0 || frame=={len(SCROLLS)-1})m05_census(frame==0?"first_idle":"last_idle",doc,root,styles);
        m02_mark("idle",10);''')
rep('    ns_box_free(root);g_hash_table_destroy(styles);ns_node_free(doc);ns_css_stylesheet_cache_drop();\n    m02_mark("cleanup",13);',
    '''    /* After QUIT only. The order is an attribution experiment, not
       an authorization to release these objects on a live page. */
    m05_drop_paint_layouts(root);m02_mark("drop_paint_layouts",12);
    ns_box_free(root);m02_mark("free_boxes",12);
    w07_release_layout_transients();m02_mark("drop_layout_pool",12);
    g_hash_table_destroy(styles);m02_mark("free_styles",12);
    ns_node_free(doc);m02_mark("free_dom",12);
    ns_css_stylesheet_cache_drop();m02_mark("drop_css_cache",12);
    w07_release_css_transients();m02_mark("cleanup",13);''')
Path(dst).write_text(s)
