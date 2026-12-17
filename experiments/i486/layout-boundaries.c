/* SPDX-License-Identifier: GPL-3.0-or-later
 * Only absent services for the offline layout experiment. No substitute
 * box algorithm or paint implementation. Abort on unsupported content.
 */
#include <stdio.h>
#include <stdlib.h>
#include "image.h"
#include "net.h"
#include "svg.h"
#include "mathml.h"
#include "font.h"
#include "media_types.h"
#include "js.h"
#include "video.h"
#include "spellcheck.h"
static void absent(const char *s){fprintf(stderr,"offline layout: unsupported %s\n",s);abort();}
void ns_image_cache_begin_generation(ns_image_cache *c){if(c)absent("image cache");}
void ns_image_cache_collect(ns_image_cache *c){if(c)absent("image cache");}
ns_image *ns_image_cache_peek(ns_image_cache *c,const char *u){(void)c;(void)u;absent("image lookup");return NULL;}
ns_image *ns_image_cache_insert_encoded(ns_image_cache *c,const char *u,const guchar *d,gsize n){(void)c;(void)u;(void)d;(void)n;absent("image decode");return NULL;}
void ns_svg_intrinsic_size(const ns_node *s,ns_svg_size *o){(void)s;(void)o;absent("SVG");}
const ns_node *ns_svg_hit_node(const ns_node *s,double w,double h,GHashTable *st,const struct ns_style *i,double x,double y){(void)s;(void)w;(void)h;(void)st;(void)i;(void)x;(void)y;absent("SVG hit");return NULL;}
void ns_svg_render_node(gfx_t *g,const ns_node *s,double w,double h,GHashTable *st,const struct ns_style *i){(void)g;(void)s;(void)w;(void)h;(void)st;(void)i;absent("SVG render");}
void ns_math_measure(const ns_node *m,double f,double *w,double *a,double *d){(void)m;(void)f;(void)w;(void)a;(void)d;absent("MathML");}
void ns_math_paint(gfx_t *g,const ns_node *m,double x,double y,double f,double r,double b,double c,double a){(void)g;(void)m;(void)x;(void)y;(void)f;(void)r;(void)b;(void)c;(void)a;absent("MathML paint");}
gboolean ns_font_family_loaded(const char *f){(void)f;return FALSE;}
guint ns_font_generation(void){return 0;}
const char *ns_media_select_source(const ns_node *e){(void)e;absent("media");return NULL;}
gfx_surface_t *ns_js_canvas_surface(ns_js *j,const ns_node *n){(void)n;if(j)absent("JS canvas");return NULL;}
const struct ns_image *ns_js_image_for_node(ns_js *j,const ns_node *n){(void)n;if(j)absent("JS image");return NULL;}
gboolean ns_media_controls_layout(const ns_node *e,double x,double y,double w,double h,ns_media_controls_rect *o){(void)e;(void)x;(void)y;(void)w;(void)h;(void)o;absent("media controls");return FALSE;}
void ns_media_controls_get(ns_js *j,const ns_node *e,ns_media_controls_state *o){(void)j;(void)e;(void)o;absent("media controls");}
gboolean ns_video_stream_is_mse(const ns_video_stream *s){(void)s;absent("video");return FALSE;}
ns_video_layer *ns_video_stream_layer(const ns_video_stream *s){(void)s;absent("video");return NULL;}
ns_video_layer *ns_video_layer_ref(ns_video_layer *l){(void)l;absent("video layer");return NULL;}
void ns_video_layer_set_composited(ns_video_layer *l,gboolean c){(void)l;(void)c;absent("video layer");}
gboolean ns_spell_available(void){return FALSE;}
gboolean ns_spell_word_ok(const char *w,gssize n,const char *l){(void)w;(void)n;(void)l;absent("spellcheck");return FALSE;}

/* Data URLs belong to the excluded image/resource pipeline, not layout. */
gboolean ns_data_url_decode(const char *url,GByteArray *out,guint64 budget,char **type,gboolean *too_large){(void)url;(void)out;(void)budget;(void)type;(void)too_large;absent("data URL decode");return FALSE;}
