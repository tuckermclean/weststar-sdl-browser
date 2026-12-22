from pathlib import Path
import sys,re
src,dst=map(Path,sys.argv[1:]);s=src.read_text()
def rep(a,b):
 global s
 assert s.count(a)==1,(s.count(a),a)
 s=s.replace(a,b)
rep('#include "plat/ns_plat.h"','') # only the removed animation clock needed platform
# Keep the exact Weststar path/shape/gradient renderer, not a second engine.
# No SMIL timelines are present in this browser.
rep('#include "smil.h"','''/* Static browser: animated overrides do not exist. */
#define NS_SMIL_MOTION_ATTR "motion"
static const char *ns_smil_attr(const ns_node *n,const char *name){(void)n;(void)name;return NULL;}
static gboolean ns_smil_node_animated(const ns_node *n){(void)n;return FALSE;}''')
for a,b in [
 ('NS_SVG_MAX_DEPTH        = 24','NS_SVG_MAX_DEPTH        = 16'),
 ('NS_SVG_MAX_TREE_DEPTH   = 256','NS_SVG_MAX_TREE_DEPTH   = 128'),
 ('NS_SVG_MAX_NODES        = 60000','NS_SVG_MAX_NODES        = 4096'),
 ('NS_SVG_MAX_INPUT_BYTES  = 8 * 1024 * 1024','NS_SVG_MAX_INPUT_BYTES  = 256 * 1024'),
 ('NS_SVG_MAX_DIM_PX       = 8192','NS_SVG_MAX_DIM_PX       = 1024'),
 ('NS_SVG_MAX_PIXELS       = 4096 * 4096','NS_SVG_MAX_PIXELS       = 1024 * 1024'),
 ('NS_SVG_MAX_MASK_BYTES   = 256 * 1024 * 1024','NS_SVG_MAX_MASK_BYTES   = 2 * 1024 * 1024'),
]:rep(a,b)
# SVG input is inert. Keep only the static API through ns_svg_decode_bytes.
rep('ns_node *doc = ns_html_parse((const char *)data, (gssize)len);','ns_node *doc = ns_html_parse_with_scripting((const char *)data, (gssize)len, FALSE);')
a='/* TRUE if SVG source bytes contain a SMIL animation element. */'
assert s.count(a)==1;s=s[:s.index(a)]
# Disallow enormous inline SVG viewports; the actual layout still owns the
# element dimensions. Most icons and diagrams easily fit the cap.
rep('    if (!cr || !svg || width <= 0 || height <= 0) return;','''    if (!cr || !svg || width <= 0 || height <= 0 ||
        !isfinite(width) || !isfinite(height) ||
        width>2048 || height>2048 || width*height>4.0*1024*1024) return;''')
rep('    if (!svg || width <= 0 || height <= 0) return NULL;','''    if (!svg || width <= 0 || height <= 0 ||
        !isfinite(width) || !isfinite(height) ||
        width>2048 || height>2048 || width*height>4.0*1024*1024) return NULL;''')
# Ensure huge path strings from inline HTML cannot blow the static profile.
# Source-size limit on external SVG alone does not cap inline path strings.
# The full path routine is also used for clips and hit testing.
rep("    if (!d) return;\n    const char *p = d;","    if (!d||strlen(d)>256u*1024u) return;\n    const char *p = d;")
# M09 replaced Weststar's dense style arrays with accessor-backed sparse
# stores. Adapt read sites to that same retained ABI (no new style object).
s,n=re.subn(r"\b([A-Za-z_]\w*)->values\[([^\]]+)\]",r"ns_style_get(\1, \2)",s)
assert n>=25,n
dst.write_text(s)
# Preserve the original missing-feature behavior behind an explicit toggle,
# so existing frozen screenshots and regressions can be checked unchanged.
s=dst.read_text()
for fn in ('ns_svg_intrinsic_size','ns_svg_render_node','ns_svg_hit_node'):
 a='\n'+fn+'('
 assert s.count(a)==1,(fn,s.count(a))
 s=s.replace(a,'\nm21_actual_'+fn+'(')
s += '''
#include <stdlib.h>
extern void m21_placeholder_intrinsic(const ns_node *,ns_svg_size *);
extern void m21_placeholder_render(gfx_t *,const ns_node *,double,double,GHashTable *,const ns_style *);
extern const ns_node *m21_placeholder_hit(const ns_node *,double,double,GHashTable *,const ns_style *,double,double);
static int m21_svg_disabled(void){
    static int flag=-1;
    if(flag<0)flag=getenv("M21_NO_SVG")!=NULL;
    return flag;
}
void ns_svg_intrinsic_size(const ns_node *n,ns_svg_size *o){
    if(m21_svg_disabled())m21_placeholder_intrinsic(n,o);else m21_actual_ns_svg_intrinsic_size(n,o);
}
void ns_svg_render_node(gfx_t *g,const ns_node *n,double w,double h,GHashTable *s,const ns_style *i){
    if(m21_svg_disabled())m21_placeholder_render(g,n,w,h,s,i);
    else m21_actual_ns_svg_render_node(g,n,w,h,s,i);
}
const ns_node *ns_svg_hit_node(const ns_node *n,double w,double h,GHashTable *s,const ns_style *i,double x,double y){
    return m21_svg_disabled()?m21_placeholder_hit(n,w,h,s,i,x,y):m21_actual_ns_svg_hit_node(n,w,h,s,i,x,y);
}
'''
dst.write_text(s)
