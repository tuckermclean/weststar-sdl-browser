"""Insert diagnostic calls only into the accepted M04 session worker.
Reversibility check verifies every other line is untouched."""
from pathlib import Path
import re,sys
src,dst=map(Path,sys.argv[1:3])
original=src.read_text()
s=original
def before(anchor,phase,frame=-1,band=-1,first=False):
    global s
    assert s.count(anchor)==1,(anchor,s.count(anchor))
    indent=re.match(r'[ \t]*',anchor)[0]
    call=f'm10_mark("{phase}",{frame},{band});'
    if first:call='if(frame==0)'+call
    s=s.replace(anchor,indent+call+'\n'+anchor)
def after(anchor,phase,frame=-1,band=-1,first=False):
    global s
    assert s.count(anchor)==1,(anchor,s.count(anchor))
    indent=re.match(r'[ \t]*',anchor)[0]
    call=f'm10_mark("{phase}",{frame},{band});'
    if first:call='if(frame==0)'+call
    s=s.replace(anchor,anchor+'\n'+indent+call)
assert s.count('#include "html.h"')==1
declaration='extern void m10_mark(const char *, int, int);'
s=s.replace('#include "html.h"','#include "html.h"\n'+declaration)
# Per request and per sheet (inline styles too).
before('    CHECK(printf("CSS ")>0);hex(href);CHECK(puts("")>=0);CHECK(!fflush(stdout));','css_fetch')
before('    ns_css_stylesheet *sh=ns_css_stylesheet_parse(css,-1);','css_parse')
after('    ns_css_stylesheet *sh=ns_css_stylesheet_parse(css,-1);','css_parse_done')
before('    CHECK(argc==7);','start')
before('    char *source=readbytes(len);','input')
before('    ns_node *doc=ns_html_parse_with_scripting(source,len,FALSE);CHECK(doc);','html_parse')
before('    free(source);ns_node_own_strings_deep(doc);ns_node_attach_backing(doc,NULL,NULL);','dom_ownership')
before('    ns_css_set_viewport(w,h);ns_paint_register_font_oracle();','setup')
before('    GPtrArray *sheets=g_ptr_array_new();collect(doc,sheets);','css_collect')
before('    GHashTable *styles=ns_css_compute_scoped(doc,(const ns_css_stylesheet *const *)sheets->pdata,NULL,sheets->len);CHECK(styles);','cascade')
before('    ns_css_relayout_leave();','cascade_done')
before('    for(guint i=0;i<sheets->len;i++)ns_css_stylesheet_free(g_ptr_array_index(sheets,i));','author_release')
before('    w07_release_css_transients();\n    ns_box *root=','css_release')
before('    ns_box *root=ns_layout_build(doc,styles,w,NULL,0,0,r00b_cache(),NULL);CHECK(root);','layout')
before('    double bottom=ns_box_max_bottom(root,h);','layout_done')
before('    w07_release_layout_transients();w07_release_css_transients();','layout_release')
before('        for(int top=0;top<h;top+=128){','frame_start','(int)frame')
before('            gfx_surface_t *surface=gfx_image_surface_create(GFX_FORMAT_ARGB32,w,rows);','surface','(int)frame','top',True)
before('            ns_paint(g,root,NULL);CHECK(gfx_status(g)==GFX_STATUS_SUCCESS);','paint','(int)frame','top',True)
before('            if(top==0)CHECK(printf("READY %d %d -\\n",doc_h,scroll)>0);','pixels','(int)frame','top',True)
after('            gfx_destroy(g);gfx_surface_destroy(surface);','band_release','(int)frame','top',True)
before('        CHECK(printf("IDLE %u %d\\n",frame,scroll)>0);','idle','(int)frame')
before('    ns_box_free(root);g_hash_table_destroy(styles);ns_node_free(doc);ns_css_stylesheet_cache_drop();','cleanup')
after('    ns_box_free(root);g_hash_table_destroy(styles);ns_node_free(doc);ns_css_stylesheet_cache_drop();','done')
# All changes are standalone calls/one declaration, not replacements.
# Preserve blank lines: the regex above must not consume preceding newlines.
stripped=re.sub(r'(?m)^[ \t]*(?:if\(frame==0\))?m10_mark\([^\n]+\);\n','',s)
stripped=stripped.replace(declaration+'\n','')
assert stripped==original,'non-diagnostic worker drift'
dst.write_text(s)
print(f'M10 worker verified: {s.count("m10_mark(")-1} standalone instrumentation sites')
