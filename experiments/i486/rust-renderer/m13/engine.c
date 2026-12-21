/* SPDX-License-Identifier: GPL-3.0-or-later */
#include "engine.h"
#include "html.h"
#include "css.h"
#include "layout.h"
#include "paint.h"
#include "image.h"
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
static void add_css(GPtrArray *sheets,const char *css,const char *media){
    if(!css||sheets->len>=32)return;
    char *lower=g_ascii_strdown(css,-1);
    if(strstr(lower,"@import")){g_free(lower);return;}
    g_free(lower);
    char *wrapped=NULL;
    if(media&&*media){wrapped=g_strdup_printf("@media %s { %s }",media,css);css=wrapped;}
    ns_css_stylesheet *s=ns_css_stylesheet_parse(css,-1);
    if(s)g_ptr_array_add(sheets,s);
    g_free(wrapped);
}
static void collect(m13_doc *d,GPtrArray *sheets){
    unsigned linked=0;
    for(ns_node *n=d->dom;n;){
        if(ns_node_is_tag(n,NS_TAG_LINK)&&rel_has_sheet(ns_element_get_attr(n,"rel"))&&linked++<32){
            const char *href=ns_element_get_attr(n,"href");
            m13_resource r={0};
            if(href&&strlen(href)<=KEY_CAP&&d->cache.fetch(d->cache.ctx,M13_CSS,href,&r)&&r.data&&r.len<=CSS_CAP){
                char *css=g_strndup((const char*)r.data,r.len);
                add_css(sheets,css,ns_element_get_attr(n,"media"));g_free(css);
            }
        }
        if(ns_node_is_tag(n,NS_TAG_STYLE)){
            const char *type=ns_element_get_attr(n,"type");
            if(!type||!*type||!g_ascii_strcasecmp(type,"text/css"))
                add_css(sheets,ns_css_style_element_text_shared(n,NULL),ns_element_get_attr(n,"media"));
        }
        if(n->first_child){n=n->first_child;continue;}
        while(n!=d->dom&&!n->next_sibling)n=n->parent;
        if(n==d->dom)break;n=n->next_sibling;
    }
}
m13_doc *m13_open(const uint8_t *html,size_t len,int w,int h,m13_fetch fetch,void *ctx){
    if(active||!html||len>HTML_CAP||w<1||w>800||h<1||h>600||!fetch)return NULL;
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
    ns_css_relayout_enter();ns_css_set_doc_base(NULL);ns_css_style_element_cache_begin();
    GPtrArray *sheets=g_ptr_array_new();collect(d,sheets);
    d->styles=ns_css_compute_scoped(d->dom,(const ns_css_stylesheet *const*)sheets->pdata,NULL,sheets->len);
    ns_css_relayout_leave();
    for(guint i=0;i<sheets->len;i++)ns_css_stylesheet_free(g_ptr_array_index(sheets,i));
    g_ptr_array_free(sheets,TRUE);
    w07_release_css_transients();
    if(!d->styles)goto fail;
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
int m13_paint(m13_doc *d,int scroll,uint8_t *rgb,size_t len){
    if(!d||d!=active||!rgb||len!=(size_t)d->width*d->height*3)return -1;
    scroll=clamp_scroll(d,scroll);
    ns_paint_set_js(NULL);ns_paint_set_anim(NULL);
    for(int top=0;top<d->height;top+=128){
        int rows=d->height-top<128?d->height-top:128;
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
    ns_css_stylesheet_cache_drop();
    for(unsigned i=0;i<d->cache.count;i++){
        ns_texture_unref(d->cache.entries[i].img.texture);
        g_free(d->cache.entries[i].key);
    }
    active=NULL;free(d);
}
