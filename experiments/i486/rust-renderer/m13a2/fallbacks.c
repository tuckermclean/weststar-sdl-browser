/* SPDX-License-Identifier: GPL-3.0-or-later
 * Browser-mode feature boundaries: do not abort on unsupported markup.
 * Never used by M11's fail-fast offline correctness harness.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include "image.h"
#include "net.h"
#include "regex.h"
#include "svg.h"
#include "mathml.h"
#include "font.h"
#include "media_types.h"
#include "js.h"
#include "video.h"
#include "spellcheck.h"

static void report(const char *s){fprintf(stderr,"M13 UNSUPPORTED %s\n",s);}
#define WARN_ONCE(s) do { static int warned; if(!warned){warned=1;report(s);} } while(0)

static double pixel_attr(const ns_node *n,const char *name){
    const char *a=ns_element_get_attr(n,name);if(!a||!*a)return 0;
    char *e;double x=strtod(a,&e);
    if(e==a||!isfinite(x)||x<=0||x>20000)return 0;
    while(*e&&g_ascii_isspace(*e))e++;
    return !*e||!strcmp(e,"px")?x:0;
}
void ns_svg_intrinsic_size(const ns_node *s,ns_svg_size *o){
    WARN_ONCE("inline SVG (placeholder)");
    *o=(ns_svg_size){0};
    o->width=pixel_attr(s,"width");o->height=pixel_attr(s,"height");
    o->has_width=o->width>0;o->has_height=o->height>0;
    if(o->has_width&&o->has_height){o->ratio=o->width/o->height;o->has_ratio=TRUE;}
    const char *v=ns_element_get_attr(s,"viewBox");
    if(v){
        double x,y,w,h;
        if(sscanf(v,"%lf%lf%lf%lf",&x,&y,&w,&h)==4&&
           isfinite(x)&&isfinite(y)&&isfinite(w)&&isfinite(h)&&w>0&&h>0&&isfinite(w/h)){
            o->ratio=w/h;o->has_ratio=TRUE;
        }
    }
}
const ns_node *ns_svg_hit_node(const ns_node *s,double w,double h,GHashTable *st,const struct ns_style *i,double x,double y){(void)s;(void)w;(void)h;(void)st;(void)i;(void)x;(void)y;return NULL;}
/* The page stays navigable; no unsupported SVG is represented as decoded. */
void ns_svg_render_node(gfx_t *g,const ns_node *s,double w,double h,GHashTable *st,const struct ns_style *i){
    (void)s;(void)st;(void)i;
    if(w<2||h<2)return;
    gfx_save(g);gfx_set_source_rgb(g,.75,.75,.75);
    gfx_set_line_width(g,1);gfx_rectangle(g,.5,.5,w-1,h-1);gfx_stroke(g);gfx_restore(g);
}
void ns_math_measure(const ns_node *m,double f,double *w,double *a,double *d){
    (void)m;WARN_ONCE("MathML (placeholder)");
    if(!isfinite(f)||f<0)f=0;
    *w=f;*a=f*.75;*d=f*.25;
}
void ns_math_paint(gfx_t *g,const ns_node *m,double x,double y,double f,double r,double b,double c,double a){
    (void)m;if(!isfinite(f)||f<=1)return;
    gfx_save(g);gfx_set_source_rgba(g,r,b,c,a);gfx_set_line_width(g,1);
    gfx_rectangle(g,x+.5,y+.5,f-1,f-1);gfx_stroke(g);gfx_restore(g);
}
gboolean ns_font_family_loaded(const char *f){(void)f;return FALSE;}
guint ns_font_generation(void){return 0;}
const char *ns_media_select_source(const ns_node *e){(void)e;WARN_ONCE("media sources");return NULL;}
gfx_surface_t *ns_js_canvas_surface(ns_js *j,const ns_node *n){(void)n;if(j)WARN_ONCE("JS canvas");return NULL;}
const struct ns_image *ns_js_image_for_node(ns_js *j,const ns_node *n){(void)n;if(j)WARN_ONCE("JS image");return NULL;}
gboolean ns_media_controls_layout(const ns_node *e,double x,double y,double w,double h,ns_media_controls_rect *o){(void)e;(void)x;(void)y;(void)w;(void)h;if(o)memset(o,0,sizeof *o);WARN_ONCE("media controls");return FALSE;}
void ns_media_controls_get(ns_js *j,const ns_node *e,ns_media_controls_state *o){(void)j;(void)e;if(o)memset(o,0,sizeof *o);}
gboolean ns_video_stream_is_mse(const ns_video_stream *s){(void)s;return FALSE;}
ns_video_layer *ns_video_stream_layer(const ns_video_stream *s){(void)s;return NULL;}
ns_video_layer *ns_video_layer_ref(ns_video_layer *l){(void)l;return NULL;}
void ns_video_layer_set_composited(ns_video_layer *l,gboolean c){(void)l;(void)c;}
gboolean ns_spell_available(void){return FALSE;}
gboolean ns_spell_word_ok(const char *w,gssize n,const char *l){(void)w;(void)n;(void)l;return FALSE;}
gboolean ns_data_url_decode(const char *url,GByteArray *out,guint64 budget,char **type,gboolean *too_large){(void)url;(void)out;(void)budget;if(type)*type=NULL;if(too_large)*too_large=FALSE;return FALSE;}

/* The old offline-boundaries.c is removed only from the browser archive. */
extern int m13_resolve(const char *,const char *,char *,size_t);
char *ns_url_resolve(const char *base,const char *href){
    if(!href)return NULL;
    char out[4097];
    return m13_resolve(base,href,out,sizeof out)?g_strdup(out):NULL;
}
gboolean ns_url_is_valid_absolute(const char *s){
    if(!s||!g_ascii_isalpha(*s))return FALSE;
    for(s++;*s;s++){
        if(*s==':')return TRUE;
        if(!g_ascii_isalnum(*s)&&*s!='+'&&*s!='-'&&*s!='.')return FALSE;
    }return FALSE;
}
gboolean ns_regex_pattern_attribute_matches(const char *value,const char *pattern){
    (void)value;(void)pattern;WARN_ONCE("HTML input pattern constraint (not enforced)");return TRUE;
}
gboolean ns_image_supports_mime(const char *mime){
    return mime&&(!g_ascii_strcasecmp(mime,"image/png")||!g_ascii_strcasecmp(mime,"image/jpeg")||!g_ascii_strcasecmp(mime,"image/gif"));
}
