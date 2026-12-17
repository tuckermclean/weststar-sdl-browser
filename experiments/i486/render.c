/* SPDX-License-Identifier: GPL-3.0-or-later
 * W06: local, trusted HTML/CSS -> real Weststar cascade/layout/paint -> PPM.
 * No engine session, network, scripting, external stylesheet loader or GUI.
 * This is a renderer experiment, not an untrusted-document sandbox.
 */
#include "html.h"
#include "css.h"
#include "layout.h"
#include "paint.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>

#define INPUT_MAX (256u*1024u)
#define CHECK(c) do { if (!(c)) { fprintf(stderr,"FAIL %s:%d: %s\n",__FILE__,__LINE__,#c); exit(1); } } while (0)
static char *read_html(const char *path,size_t *len){
    FILE *f=fopen(path,"rb");CHECK(f);
    char *s=malloc(INPUT_MAX+1);CHECK(s);
    *len=fread(s,1,INPUT_MAX+1,f);
    CHECK(!ferror(f)&&*len<=INPUT_MAX);
    CHECK(!fclose(f));s[*len]=0;return s;
}
static int dimension(const char *s,int max){
    char *end;errno=0;long n=strtol(s,&end,10);
    CHECK(!errno&&end!=s&&!*end&&n>0&&n<=max);return (int)n;
}
/* Walk the real DOM in document order, with the real style element cache.
 * Only embedded author CSS is admitted. External resource services remain
 * deliberately absent. A limit on stylesheet count bounds this adapter. */
static void collect(ns_node *doc,GPtrArray *sheets){
    ns_node *n=doc;
    while(n){
        if(ns_node_is_tag(n,NS_TAG_LINK)){
            const char *rel=ns_element_get_attr(n,"rel");
            if(rel){char *lower=g_ascii_strdown(rel,-1);
                if(strstr(lower,"stylesheet")){fprintf(stderr,"external stylesheet unsupported\n");exit(2);}
                g_free(lower);}
        }
        if(ns_node_is_tag(n,NS_TAG_STYLE)){
            const char *type=ns_element_get_attr(n,"type");
            if(!type||!*type||!g_ascii_strcasecmp(type,"text/css")){
                const char *css=ns_css_style_element_text_shared(n,NULL);
                if(css){
                    char *lower=g_ascii_strdown(css,-1);
                    if(strstr(lower,"@import")){fprintf(stderr,"CSS imports unsupported\n");exit(2);}
                    g_free(lower);
                    CHECK(sheets->len<32);
                    ns_css_stylesheet *sh=ns_css_stylesheet_from_style_text_cached(n,css);CHECK(sh);
                    g_ptr_array_add(sheets,sh);
                }
            }
        }
        if(n->first_child){n=n->first_child;continue;}
        while(n!=doc&&!n->next_sibling)n=n->parent;
        if(n==doc)break;
        n=n->next_sibling;
    }
}
static void write_ppm(gfx_surface_t *s,const char *path,int w,int h){
    FILE *f=fopen(path,"wb");CHECK(f);
    CHECK(fprintf(f,"P6\n%d %d\n255\n",w,h)>0);
    gfx_surface_flush(s);
    unsigned char *data=gfx_image_surface_get_data(s);int stride=gfx_image_surface_get_stride(s);
    for(int y=0;y<h;y++)for(int x=0;x<w;x++){
        uint32_t v;memcpy(&v,data+(size_t)y*stride+4*x,4);
        unsigned char rgb[]={v>>16,v>>8,v};CHECK(fwrite(rgb,1,3,f)==3);
    }
    CHECK(!fclose(f));
}
static void diagnostics(const ns_box *root,ns_node *doc){
    const char *ids[]={"panel","flex","red","green","grid","blue","yellow","table","cell-a","cell-b"};
    for(unsigned i=0;i<sizeof ids/sizeof ids[0];i++){
        ns_node *n=ns_node_find_by_id(doc,ids[i]);if(!n)continue;
        const ns_box *b=ns_box_find(root,n);if(!b)continue;
        double x,y,w,h;ns_box_border_rect(b,&x,&y,&w,&h);
        fprintf(stderr,"box %s x=%g y=%g w=%g h=%g\n",ids[i],x,y,w,h);
    }
}
int main(int argc,char **argv){
    const char *input="experiments/i486/fixtures/w06.html",*output="out/document.ppm";
    int w=320,h=160;
    if(argc==5){input=argv[1];output=argv[2];w=dimension(argv[3],800);h=dimension(argv[4],600);}
    else if(argc!=1){fprintf(stderr,"usage: %s [input.html output.ppm width height]\n",argv[0]);return 2;}
    size_t len;char *source=read_html(input,&len);
    ns_node *doc=ns_html_parse_with_scripting(source,(gssize)len,FALSE);CHECK(doc);
    ns_css_set_viewport(w,h);ns_paint_register_font_oracle();
    ns_css_relayout_enter();ns_css_set_doc_base(NULL);ns_css_style_element_cache_begin();
    GPtrArray *sheets=g_ptr_array_new();collect(doc,sheets);
    GHashTable *styles=ns_css_compute_scoped(doc,(const ns_css_stylesheet *const *)sheets->pdata,NULL,sheets->len);CHECK(styles);
    ns_css_relayout_leave();
    ns_box *root=ns_layout_build(doc,styles,w,NULL,0,0,NULL,NULL);CHECK(root);
    diagnostics(root,doc);
    gfx_surface_t *surface=gfx_image_surface_create(GFX_FORMAT_ARGB32,w,h);CHECK(gfx_surface_status(surface)==GFX_STATUS_SUCCESS);
    gfx_t *g=gfx_create(surface);CHECK(gfx_status(g)==GFX_STATUS_SUCCESS);
    ns_paint_set_js(NULL);ns_paint_set_anim(NULL);ns_paint_set_device_viewport(0,0,w,h);
    /* The upstream painter owns ALL document drawing. */
    ns_paint(g,root,NULL);
    CHECK(gfx_status(g)==GFX_STATUS_SUCCESS);
    write_ppm(surface,output,w,h);
    gfx_destroy(g);gfx_surface_destroy(surface);ns_box_free(root);
    g_hash_table_destroy(styles);
    for(guint i=0;i<sheets->len;i++)ns_css_stylesheet_free(g_ptr_array_index(sheets,i));
    g_ptr_array_free(sheets,TRUE);ns_node_free(doc);ns_css_stylesheet_cache_drop();free(source);
    printf("W06 rendered %s -> %s (%dx%d) using native ns_paint\n",input,output,w,h);
    return 0;
}
