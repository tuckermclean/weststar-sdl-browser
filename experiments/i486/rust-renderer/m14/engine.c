/* SPDX-License-Identifier: GPL-3.0-or-later */
#include "engine.h"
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
struct m13_doc {
    ns_node *dom;
    GHashTable *styles;
    ns_box *root;
    int width,height,doc_height;
    gboolean scroll_reuse;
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
/* Conservative fallback when painting depends on viewport position or band
 * boundaries. Inspect computed styles including generated-content styles. */
static gboolean style_scroll_safe(const ns_style *s){
    if(!s)return TRUE;
    const ns_css_value *pos=ns_style_get(s,NS_CSS_POSITION);
    if(ns_css_keyword_is(pos,"fixed")||ns_css_keyword_is(pos,"sticky"))return FALSE;
    for(const ns_css_value *v=ns_style_get(s,NS_CSS_BACKGROUND_ATTACHMENT);v;v=v->next_layer)
        if(ns_css_keyword_is(v,"fixed"))return FALSE;
    const unsigned effects[]={NS_CSS_TRANSFORM,NS_CSS_TRANSLATE,NS_CSS_ROTATE,NS_CSS_SCALE,NS_CSS_FILTER,NS_CSS_MASK_IMAGE,NS_CSS_CLIP_PATH,NS_CSS_BOX_SHADOW,NS_CSS_TEXT_SHADOW,NS_CSS_MIX_BLEND_MODE,NS_CSS_PERSPECTIVE};
    for(unsigned i=0;i<sizeof effects/sizeof *effects;i++){
        const ns_css_value *v=ns_style_get(s,effects[i]);
        if(v&&!ns_css_keyword_is(v,"none")&&!ns_css_keyword_is(v,"normal"))return FALSE;
    }
    const ns_css_value *opacity=ns_style_get(s,NS_CSS_OPACITY);
    if(opacity && ns_css_length_or(opacity,0)!=1.0)return FALSE;
    return style_scroll_safe(s->before)&&style_scroll_safe(s->after)&&style_scroll_safe(s->first_letter)&&style_scroll_safe(s->first_line)&&style_scroll_safe(s->marker);
}
static gboolean document_scroll_safe(GHashTable *styles){
    GHashTableIter it;gpointer value;
    g_hash_table_iter_init(&it,styles);
    while(g_hash_table_iter_next(&it,NULL,&value))if(!style_scroll_safe(value))return FALSE;
    return TRUE;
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
    d->scroll_reuse=document_scroll_safe(d->styles);
    fprintf(stderr,"M14 scroll_reuse=%d\n",d->scroll_reuse);
    d->root=ns_layout_build(d->dom,d->styles,w,NULL,0,0,&d->cache,NULL);
    if(!d->root)goto fail;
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
    int first=0,last=d->height;
    if(d->scroll_reuse&&previous>=0&&previous<=d->doc_height-d->height){
        int delta=scroll-previous;
        size_t stride=(size_t)d->width*3;
        if(delta>0&&delta<d->height){
            memmove(rgb,rgb+(size_t)delta*stride,(size_t)(d->height-delta)*stride);
            first=d->height-delta;
        }else if(delta<0&&-delta<d->height){
            memmove(rgb+(size_t)(-delta)*stride,rgb,(size_t)(d->height+delta)*stride);
            last=-delta;
        }else if(delta==0){first=last=0;}
    }
    if(paint_rows)*paint_rows=last-first;
    ns_paint_set_js(NULL);ns_paint_set_anim(NULL);
    for(int top=first;top<last;top+=128){
        int rows=last-top<128?last-top:128;
        gfx_surface_t *s=gfx_image_surface_create(GFX_FORMAT_ARGB32,d->width,rows);
        if(gfx_surface_status(s)!=GFX_STATUS_SUCCESS){gfx_surface_destroy(s);return -1;}
        gfx_surface_set_device_offset(s,0,-top);
        gfx_t *g=gfx_create(s);
        if(gfx_status(g)!=GFX_STATUS_SUCCESS){gfx_destroy(g);gfx_surface_destroy(s);return -1;}
        gfx_set_source_rgb(g,1,1,1);gfx_paint(g);
        ns_paint_set_device_viewport(0,0,d->width,d->height);
        gfx_translate(g,0,-scroll);ns_paint(g,d->root,NULL);
        if(gfx_status(g)!=GFX_STATUS_SUCCESS){gfx_destroy(g);gfx_surface_destroy(s);return -1;}
        gfx_surface_flush(s);const uint8_t *p=gfx_image_surface_get_data(s);
        int stride=gfx_image_surface_get_stride(s);
        for(int y=0;y<rows;y++)for(int x=0;x<d->width;x++){
            uint32_t v;memcpy(&v,p+(size_t)y*stride+4*x,4);
            size_t i=((size_t)(top+y)*d->width+x)*3;
            rgb[i]=v>>16;rgb[i+1]=v>>8;rgb[i+2]=v;
        }
        gfx_destroy(g);gfx_surface_destroy(s);
    }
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
