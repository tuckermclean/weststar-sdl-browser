/* SPDX-License-Identifier: GPL-3.0-or-later */
#include "../m14/engine.h" /* Explicit browser ABI, not Weststar's engine.h. */
#include "html.h"
#include "css.h"
#include "layout.h"
#include "paint.h"
#include "image.h"
#include "net.h"
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <stdio.h>
#include <time.h>
#include <float.h>

extern void w07_release_css_transients(void);
extern void w07_release_layout_transients(void);
#define HTML_CAP (1024u*1024u)
#define CSS_CAP (512u*1024u)
#define IMAGE_CAP (4u*1024u*1024u)
#define IMAGE_TOTAL (6u*1024u*1024u)
#define ENTRIES 240
#define KEY_CAP 2048
struct ns_image_cache {
    unsigned count;
    size_t bytes;
    m13_fetch fetch;
    void *ctx;
    struct { ns_image img; char *key; } entries[ENTRIES];
};
#define MAX_RISK_SPANS 256
#define MAX_H 600
#define BAND_H 128
struct damage_span { int top,bottom; };
struct m13_doc {
    ns_node *dom;
    GHashTable *styles;
    ns_box *root;
    int width,height,doc_height;
    gboolean scroll_reuse,profile;
    unsigned risk_count,local_effects,global_effects;
    struct damage_span risks[MAX_RISK_SPANS];
    struct ns_image_cache cache;
};
static m13_doc *active;

void ns_image_cache_begin_generation(ns_image_cache *c){(void)c;}
void ns_image_cache_collect(ns_image_cache *c){(void)c;}
ns_image *ns_image_cache_peek(ns_image_cache *c,const char *url){
    if(!c||!url||!*url||strlen(url)>KEY_CAP)return NULL;
    for(unsigned i=0;i<c->count;i++)
        if(!strcmp(c->entries[i].key,url))
            return c->entries[i].img.loaded?&c->entries[i].img:NULL;
    if(c->count==ENTRIES)return NULL;
    unsigned i=c->count++;
    c->entries[i].key=g_strdup(url);
    ns_image *im=&c->entries[i].img;
    m13_resource r={0};
    if(!c->fetch(c->ctx,M13_IMAGE,url,&r)||!r.data||!r.width||!r.height||
       r.width>4096||r.height>4096||
       (uint64_t)r.width*r.height*4!=r.len||r.len>IMAGE_CAP||
       r.len>IMAGE_TOTAL-c->bytes)return NULL;
    GBytes *b=g_bytes_new_static(r.data,r.len);
    im->texture=ns_texture_new(r.width,r.height,NS_TEXTURE_BGRA_PREMULTIPLIED,b,r.width*4);
    g_bytes_unref(b);
    if(!im->texture)return NULL;
    im->url=c->entries[i].key;
    im->natural_width=r.width;im->natural_height=r.height;
    im->bytes=r.len;im->loaded=TRUE;c->bytes+=r.len;
    return im;
}
ns_image *ns_image_cache_insert_encoded(ns_image_cache *c,const char *u,const guchar *d,gsize n){
    (void)d;(void)n;
    return ns_image_cache_peek(c,u);
}
static gboolean rel_has_sheet(const char *rel){
    if(!rel)return FALSE;
    while(*rel){while(*rel&&g_ascii_isspace(*rel))rel++;
        const char *s=rel;while(*rel&&!g_ascii_isspace(*rel))rel++;
        if(rel-s==10&&!g_ascii_strncasecmp(s,"stylesheet",10))return TRUE;}
    return FALSE;
}
/* Reserve the parent's slot before descending; imports precede their owner in
 * cascade order. The path stack detects cycles without suppressing legitimate
 * repeated imports from separate branches. Limits bound both depth and total
 * fetch attempts, even when resources fail. */
#define SHEET_CAP 32
#define IMPORT_DEPTH 8
struct sheet_walk {
    GPtrArray *sheets;
    m13_doc *doc;
    const char *stack[IMPORT_DEPTH+1];
    unsigned slots, attempts;
};
static void add_css(struct sheet_walk *,const char *,size_t,const char *,const char *,const char *,unsigned);
static void fetch_css(struct sheet_walk *w,const char *url,const char *media,const char *layer,unsigned depth){
    if(!url||strlen(url)>KEY_CAP||w->slots>=SHEET_CAP||w->attempts>=SHEET_CAP||depth>IMPORT_DEPTH)return;
    for(unsigned i=0;i<depth;i++)if(w->stack[i]&&!strcmp(w->stack[i],url)){
        fprintf(stderr,"M14 CSS cycle: %s\n",url);return;
    }
    if(media&&*media&&!ns_css_media_query_matches(media))return;
    w->attempts++;
    m13_resource r={0};
    if(!w->doc->cache.fetch(w->doc->cache.ctx,M13_CSS,url,&r)||!r.data||r.len>CSS_CAP)return;
    /* Own the response base and bytes: recursion can replace Rust scratch. */
    char *base=g_strdup(r.final_url?r.final_url:url);
    for(unsigned i=0;i<depth;i++)if(w->stack[i]&&!strcmp(w->stack[i],base)){
        fprintf(stderr,"M14 CSS redirect cycle: %s\n",base);g_free(base);return;
    }
    char *css=g_strndup((const char*)r.data,r.len);
    add_css(w,css,strlen(css),base,media,layer,depth);
    g_free(css);g_free(base);
}
static void add_css(struct sheet_walk *w,const char *css,size_t len,const char *base,const char *media,const char *layer,unsigned depth){
    if(!css||w->slots>=SHEET_CAP||depth>IMPORT_DEPTH)return;
    if(media&&*media&&!ns_css_media_query_matches(media))return;
    w->slots++;
    /* NULL cache key returns a fresh, owned, lazy author sheet. The existing
     * import parser handles media, supports() and nested layer names. */
    GBytes *bytes=g_bytes_new_static(css,len);
    ns_css_stylesheet *s=ns_css_stylesheet_parse_import_cached(NULL,layer,bytes);
    g_bytes_unref(bytes);
    if(!s)return;
    ns_css_stylesheet_resolve_urls(s,base);
    w->stack[depth]=base;
    if(s->imports)for(guint i=0;i<s->imports->len;i++){
        ns_css_import *im=&g_array_index(s->imports,ns_css_import,i);
        char *url=ns_url_resolve(base,im->url);
        fetch_css(w,url,im->media,im->layer_name,depth+1);
        g_free(url);
    }
    w->stack[depth]=NULL;
    g_ptr_array_add(w->sheets,s);
}
static void collect(m13_doc *d,GPtrArray *sheets,const char *base){
    struct sheet_walk walk={.sheets=sheets,.doc=d};
    for(ns_node *n=d->dom;n;){
        if(ns_node_is_tag(n,NS_TAG_LINK)&&rel_has_sheet(ns_element_get_attr(n,"rel"))){
            const char *href=ns_element_get_attr(n,"href");
            if(href){char *url=ns_url_resolve(base,href);fetch_css(&walk,url,ns_element_get_attr(n,"media"),NULL,0);g_free(url);}
        }
        if(ns_node_is_tag(n,NS_TAG_STYLE)){
            const char *type=ns_element_get_attr(n,"type");
            if(!type||!*type||!g_ascii_strcasecmp(type,"text/css")){
                const char *css=ns_css_style_element_text_shared(n,NULL);
                if(css)add_css(&walk,css,strlen(css),base,ns_element_get_attr(n,"media"),NULL,0);
            }
        }
        if(n->first_child){n=n->first_child;continue;}
        while(n!=d->dom&&!n->next_sibling)n=n->parent;
        if(n==d->dom)break;n=n->next_sibling;
    }
    fprintf(stderr,"M14 CSS sheets=%u attempts=%u\n",sheets->len,walk.attempts);
}
/* M15: classify only rendered boxes, including inline attributes and
 * atomics. Transform, position:fixed/sticky, masks and unknown filters remain
 * full-page fallbacks. Known local paint effects invalidate their vertical
 * extent, not the rest of the document. Repaint affected 128-row reference
 * bands in full to preserve the exact old group's clip/edge behavior. */
enum { RISK_LOCAL=1, RISK_GLOBAL=2, RISK_FIXED_BG=4, RISK_SUBTREE=8 };
static gboolean is_effect(const ns_css_value *v){
    return v&&!ns_css_keyword_is(v,"none")&&!ns_css_keyword_is(v,"normal");
}
static gboolean color_filter(const ns_css_value *v){
    if(!v||v->kind!=NS_CSS_V_KEYWORD||!v->u.keyword)return FALSE;
    const char *p=v->u.keyword;
    const char *names[]={"grayscale(","invert(","brightness(","contrast(","opacity(","saturate(","sepia(","hue-rotate("};
    while(*p){
        while(g_ascii_isspace(*p))p++;
        if(!*p)return TRUE;
        gboolean found=FALSE;
        for(unsigned i=0;i<sizeof names/sizeof *names;i++){
            size_t n=strlen(names[i]);if(!g_ascii_strncasecmp(p,names[i],n)){p+=n;found=TRUE;break;}
        }
        if(!found)return FALSE;
        /* No nested functional arguments or URL filters in this classifier. */
        while(*p&&*p!=')'){if(*p=='('||*p=='\\')return FALSE;p++;}
        if(!*p)return FALSE;p++;
    }
    return TRUE;
}
static unsigned style_risk(const ns_style *s,double *pad,unsigned depth){
    if(!s)return 0;
    if(depth>8)return RISK_GLOBAL;
    unsigned risk=0;
    const ns_css_value *pos=ns_style_get(s,NS_CSS_POSITION);
    if(ns_css_keyword_is(pos,"fixed")||ns_css_keyword_is(pos,"sticky"))risk|=RISK_GLOBAL;
    for(const ns_css_value *v=ns_style_get(s,NS_CSS_BACKGROUND_ATTACHMENT);v;v=v->next_layer)
        if(ns_css_keyword_is(v,"fixed"))risk|=RISK_LOCAL|RISK_FIXED_BG;
    const unsigned effects[]={NS_CSS_TRANSFORM,NS_CSS_TRANSLATE,NS_CSS_ROTATE,NS_CSS_SCALE,NS_CSS_MASK_IMAGE,NS_CSS_CLIP_PATH,NS_CSS_MIX_BLEND_MODE,NS_CSS_PERSPECTIVE};
    for(unsigned i=0;i<sizeof effects/sizeof *effects;i++)if(is_effect(ns_style_get(s,effects[i])))risk|=RISK_GLOBAL;
    const ns_css_value *filter=ns_style_get(s,NS_CSS_FILTER);
    if(is_effect(filter))risk|=color_filter(filter)?(RISK_LOCAL|RISK_SUBTREE):RISK_GLOBAL;
    const ns_css_value *op=ns_style_get(s,NS_CSS_OPACITY);
    if(op&&ns_css_length_or(op,0)!=1.0)risk|=RISK_LOCAL|RISK_SUBTREE;
    const unsigned shadows[]={NS_CSS_BOX_SHADOW,NS_CSS_TEXT_SHADOW};
    for(unsigned i=0;i<sizeof shadows/sizeof *shadows;i++){
        const ns_css_value *v=ns_style_get(s,shadows[i]);
        if(!is_effect(v))continue;
        if(v->kind!=NS_CSS_V_SHADOW||!v->u.shadow){risk|=RISK_GLOBAL;continue;}
        risk|=RISK_LOCAL;
        const ns_css_shadow_list *sl=v->u.shadow;
        if(sl->n<0||sl->n>NS_CSS_SHADOWS_MAX){risk|=RISK_GLOBAL;continue;}
        for(int j=0;j<sl->n;j++){
            const ns_css_shadow *sh=&sl->s[j];if(sh->inset)continue;
            double reach=fabs(sh->y)+fabs(sh->spread)+4.0*fabs(sh->blur)+16;
            /* The painter consumes the resolved numeric fields. Be conservative
             * about any unresolved relative-length components. */
            for(int k=0;k<4;k++)if(sh->em[k]||sh->rem[k])risk|=RISK_GLOBAL;
            if(!isfinite(reach)||reach>20000)risk|=RISK_GLOBAL;
            else if(reach>*pad)*pad=reach;
        }
    }
    const ns_style *pseudo[]={s->before,s->after,s->first_letter,s->first_line,s->placeholder,s->marker,s->selection,s->backdrop,s->file_selector_button,s->progress_value};
    for(unsigned i=0;i<sizeof pseudo/sizeof *pseudo;i++)if(pseudo[i]){unsigned r=style_risk(pseudo[i],pad,depth+1);if(r&RISK_LOCAL)r|=RISK_SUBTREE;risk|=r;}
    return risk;
}
/* Layout's precomputed paint bounds are intentionally unbounded for animations,
 * transitions or viewport attachment. No animations run here, but the bounds
 * may still be unbounded. For a leaf use its own layout rect; for any other
 * unbounded local group keep the safe full-redraw path. */
static gboolean span_of(const ns_box *b,double dy,double pad,gboolean subtree,int *lo,int *hi){
    double y=b->y,y1=b->y+b->margin.top+ns_box_border_height(b)+b->margin.bottom;
    if(subtree&&isfinite(b->paint_top)&&isfinite(b->paint_bottom)&&fabs(b->paint_top)<DBL_MAX/2&&fabs(b->paint_bottom)<DBL_MAX/2){
        y=fmin(y,b->paint_top);y1=fmax(y1,b->paint_bottom);
    }else if(subtree&&(b->first_child||(b->inline_atomics&&b->inline_atomics->len)))return FALSE;
    y+=dy-pad;y1+=dy+pad;
    if(!isfinite(y)||!isfinite(y1)||y>y1||fabs(y)>1000000||fabs(y1)>1000000)return FALSE;
    *lo=(int)floor(y);*hi=(int)ceil(y1);return TRUE;
}
static gboolean add_risk(m13_doc *d,const ns_box *b,double dy,double pad,gboolean subtree){
    int lo,hi;if(!span_of(b,dy,pad,subtree,&lo,&hi))return FALSE;
    /* Keep a bounded index; coalesce overlapping spans as we insert. */
    for(unsigned i=0;i<d->risk_count;){
        struct damage_span p=d->risks[i];
        if(lo<=p.bottom&&hi>=p.top){
            if(p.top<lo)lo=p.top;if(p.bottom>hi)hi=p.bottom;
            d->risks[i]=d->risks[--d->risk_count];i=0;
        }else i++;
    }
    if(d->risk_count==MAX_RISK_SPANS)return FALSE;
    d->risks[d->risk_count++]=(struct damage_span){lo,hi};return TRUE;
}
/* Inline atoms are translated by the text painter: use their owner box's
 * entire ink extent for risk, never assume the atom's stored x/y is final. */
static gboolean scan_box(m13_doc *d,const ns_box *b,double dy,const ns_box *atomic_owner,double owner_dy,unsigned depth){
    if(!b)return TRUE;
    if(depth>512)return FALSE;
    double pad=16;
    unsigned risk=style_risk(b->style,&pad,0);
    for(guint i=0;b->attrs&&i<b->attrs->len;i++){
        const ns_inline_attr *a=&g_array_index(b->attrs,ns_inline_attr,i);
        unsigned r=style_risk(a->style,&pad,0);if(r&RISK_LOCAL)r|=RISK_SUBTREE;risk|=r;
    }
    if((risk&RISK_FIXED_BG)&&(!b->parent||(b->dom&&(ns_node_is_tag(b->dom,NS_TAG_HTML)||ns_node_is_tag(b->dom,NS_TAG_BODY)))))risk|=RISK_GLOBAL;
    if(risk&RISK_GLOBAL){
        if(d->global_effects++<8)fprintf(stderr,"M15 GLOBAL style tag=%s class=%.100s y=%.0f\n",b->dom&&b->dom->name?b->dom->name:"?",b->dom&&ns_element_get_attr(b->dom,"class")?ns_element_get_attr(b->dom,"class"):"",b->y);
        return FALSE;
    }
    if(risk&RISK_LOCAL){
        const ns_box *owner=atomic_owner?atomic_owner:b;
        double shift=atomic_owner?owner_dy:dy;
        if(!add_risk(d,owner,shift,pad,atomic_owner||(risk&RISK_SUBTREE))){
            fprintf(stderr,"M15 GLOBAL unbounded/local spans tag=%s y=%.0f\n",b->dom&&b->dom->name?b->dom->name:"?",b->y);return FALSE;
        }
        d->local_effects++;
    }
    for(const ns_box *c=b->first_child;c;c=c->next_sibling)
        if(!scan_box(d,c,dy-b->scroll_y,atomic_owner,owner_dy,depth+1))return FALSE;
    for(guint i=0;b->inline_atomics&&i<b->inline_atomics->len;i++){
        const ns_inline_atomic *a=&g_array_index(b->inline_atomics,ns_inline_atomic,i);
        if(!scan_box(d,a->box,dy,atomic_owner?atomic_owner:b,atomic_owner?owner_dy:dy,depth+1))return FALSE;
    }
    return TRUE;
}
static uint64_t now_us(void){
    struct timespec t;if(clock_gettime(CLOCK_MONOTONIC,&t))return 0;
    return (uint64_t)t.tv_sec*1000000u+(uint64_t)t.tv_nsec/1000u;
}
static void mark_rows(uint8_t *dirty,int h,int lo,int hi,int bands){
    if(lo<0)lo=0;if(hi>h)hi=h;if(hi<=lo)return;
    if(bands){lo=lo/BAND_H*BAND_H;hi=((hi+BAND_H-1)/BAND_H)*BAND_H;if(hi>h)hi=h;}
    memset(dirty+lo,1,(size_t)(hi-lo));
}
m13_doc *m13_open(const uint8_t *html,size_t len,int w,int h,const char *base,m13_fetch fetch,void *ctx){
    if(active||!html||len>HTML_CAP||w<1||w>800||h<1||h>600||!fetch||!base)return NULL;
    m13_doc *d=calloc(1,sizeof *d);
    if(!d)return NULL;
    active=d;d->width=w;d->height=h;d->cache.fetch=fetch;d->cache.ctx=ctx;
    setenv("NS_NO_INCR_RESTYLE","1",1);
    char *source=malloc(len+1);
    if(!source)goto fail;
    memcpy(source,html,len);source[len]=0;
    d->dom=ns_html_parse_with_scripting(source,len,FALSE);
    free(source);
    if(!d->dom)goto fail;
    ns_node_own_strings_deep(d->dom);ns_node_attach_backing(d->dom,NULL,NULL);
    ns_css_set_viewport(w,h);ns_paint_register_font_oracle();
    ns_css_relayout_enter();ns_css_set_doc_base(base);ns_css_style_element_cache_begin();
    GPtrArray *sheets=g_ptr_array_new();collect(d,sheets,base);
    d->styles=ns_css_compute_scoped(d->dom,(const ns_css_stylesheet *const*)sheets->pdata,NULL,sheets->len);
    ns_css_relayout_leave();
    for(guint i=0;i<sheets->len;i++)ns_css_stylesheet_free(g_ptr_array_index(sheets,i));
    g_ptr_array_free(sheets,TRUE);
    w07_release_css_transients();
    if(!d->styles)goto fail;
    d->root=ns_layout_build(d->dom,d->styles,w,NULL,0,0,&d->cache,NULL);
    if(!d->root)goto fail;
    d->profile=getenv("M15_PROFILE")!=NULL;
    d->scroll_reuse=scan_box(d,d->root,0,NULL,0,0);
    fprintf(stderr,"M15 plan reuse=%d spans=%u local=%u global=%u\n",d->scroll_reuse,d->risk_count,d->local_effects,d->global_effects);
    for(unsigned i=0;i<d->risk_count&&i<32;i++)fprintf(stderr,"M15 span %d %d\n",d->risks[i].top,d->risks[i].bottom);
    double bottom=ns_box_max_bottom(d->root,h);
    d->doc_height=isfinite(bottom)?(int)fmin(20000,fmax(h,ceil(bottom))):h;
    w07_release_layout_transients();w07_release_css_transients();
    return d;
fail:
    m13_close(d);return NULL;
}
int m13_height(const m13_doc *d){return d?d->doc_height:0;}
static int clamp_scroll(m13_doc *d,int scroll){
    if(scroll<0)return 0;
    return scroll>d->doc_height-d->height?d->doc_height-d->height:scroll;
}
int m13_paint(m13_doc *d,int scroll,int previous,uint8_t *rgb,size_t len,int *paint_rows){
    if(!d||d!=active||!rgb||len!=(size_t)d->width*d->height*3)return -1;
    scroll=clamp_scroll(d,scroll);
    uint8_t dirty[MAX_H]={0};
    uint64_t t0=d->profile?now_us():0, prep=0,setup=0,raster=0,pack=0,cleanup=0;
    unsigned passes=0;
    int h=d->height;
    if(previous>=0&&previous<=d->doc_height-h&&scroll==previous){
        if(paint_rows)*paint_rows=0;return scroll;
    }
    if(d->scroll_reuse&&previous>=0&&previous<=d->doc_height-h&&abs(scroll-previous)<h){
        int delta=scroll-previous;
        size_t stride=(size_t)d->width*3;
        if(delta>0){
            memmove(rgb,rgb+(size_t)delta*stride,(size_t)(h-delta)*stride);
            mark_rows(dirty,h,h-delta,h,0);
        }else{
            memmove(rgb+(size_t)(-delta)*stride,rgb,(size_t)(h+delta)*stride);
            mark_rows(dirty,h,0,-delta,0);
        }
        /* Local content is anchored to the document, including the clip of
         * fixed backgrounds on ordinary (non-root) elements. Shifted old ink
         * and new ink have the same document span. Reference-band repaint also
         * avoids changed group boundaries for effects. */
        for(unsigned i=0;i<d->risk_count;i++)mark_rows(dirty,h,d->risks[i].top-scroll,d->risks[i].bottom-scroll,1);
    }else mark_rows(dirty,h,0,h,0);
    int painted=0;for(int i=0;i<h;i++)painted+=dirty[i]!=0;
    if(paint_rows)*paint_rows=painted;
    if(d->profile)prep=now_us()-t0;
    ns_paint_set_js(NULL);ns_paint_set_anim(NULL);
    for(int top=0;top<h;){
        if(!dirty[top]){top++;continue;}
        int end=((top/BAND_H)+1)*BAND_H;if(end>h)end=h;
        int last=top+1;while(last<end&&dirty[last])last++;
        int rows=last-top;
        uint64_t t=d->profile?now_us():0;
        passes++;
        gfx_surface_t *s=gfx_image_surface_create(GFX_FORMAT_ARGB32,d->width,rows);
        if(gfx_surface_status(s)!=GFX_STATUS_SUCCESS){gfx_surface_destroy(s);return -1;}
        gfx_surface_set_device_offset(s,0,-top);
        gfx_t *g=gfx_create(s);
        if(gfx_status(g)!=GFX_STATUS_SUCCESS){gfx_destroy(g);gfx_surface_destroy(s);return -1;}
        gfx_set_source_rgb(g,1,1,1);gfx_paint(g);
        ns_paint_set_device_viewport(0,0,d->width,d->height);
        gfx_translate(g,0,-scroll);
        if(d->profile){setup+=now_us()-t;t=now_us();}
        ns_paint(g,d->root,NULL);
        if(d->profile){raster+=now_us()-t;t=now_us();}
        if(gfx_status(g)!=GFX_STATUS_SUCCESS){gfx_destroy(g);gfx_surface_destroy(s);return -1;}
        gfx_surface_flush(s);const uint8_t *p=gfx_image_surface_get_data(s);
        int stride=gfx_image_surface_get_stride(s);
        for(int y=0;y<rows;y++)for(int x=0;x<d->width;x++){
            uint32_t v;memcpy(&v,p+(size_t)y*stride+4*x,4);
            size_t i=((size_t)(top+y)*d->width+x)*3;
            rgb[i]=v>>16;rgb[i+1]=v>>8;rgb[i+2]=v;
        }
        if(d->profile){pack+=now_us()-t;t=now_us();}
        gfx_destroy(g);gfx_surface_destroy(s);
        if(d->profile)cleanup+=now_us()-t;
        top=last;
    }
    if(d->profile)fprintf(stderr,"M15 PROFILE scroll=%d rows=%d passes=%u prep_us=%llu setup_us=%llu raster_us=%llu pack_us=%llu cleanup_us=%llu\n",scroll,painted,passes,(unsigned long long)prep,(unsigned long long)setup,(unsigned long long)raster,(unsigned long long)pack,(unsigned long long)cleanup);
    return scroll;
}
int m13_hit(m13_doc *d,int scroll,int x,int y,char *out,size_t cap){
    if(!d||d!=active||x<0||y<0||x>=d->width||y>=d->height||!out||cap==0)return -1;
    scroll=clamp_scroll(d,scroll);
    ns_box_set_hit_viewport(0,scroll);
    const char *href=ns_box_hit_link(d->root,x,y+scroll);
    if(!href||!*href){out[0]=0;return 0;}
    size_t n=strlen(href);
    if(n>=cap)return -1;
    memcpy(out,href,n+1);return (int)n;
}
void m13_close(m13_doc *d){
    if(!d||d!=active)return;
    if(d->root)ns_box_free(d->root);
    if(d->styles)g_hash_table_destroy(d->styles);
    if(d->dom)ns_node_free(d->dom);
    ns_css_set_doc_base(NULL);
    ns_css_stylesheet_cache_drop();
    for(unsigned i=0;i<d->cache.count;i++){
        ns_texture_unref(d->cache.entries[i].img.texture);
        g_free(d->cache.entries[i].key);
    }
    active=NULL;free(d);
}
