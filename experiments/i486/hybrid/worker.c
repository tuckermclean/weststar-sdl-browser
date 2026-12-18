/* SPDX-License-Identifier: GPL-3.0-or-later
 * H01: one-shot Weststar worker. Network and GUI belong to Stele.
 * Trusted-document experiment, NOT a sandbox.
 * stdin: exact HTML bytes; then replies to CSS requests.
 * stdout: CSS <hex href>\n; READY <height> <scroll> <hex link or ->\n;
 * then RGB888 viewport pixels (unless hit-only). Diagnostics to stderr.
 */
#include "html.h"
#include "css.h"
#include "layout.h"
#include "paint.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <errno.h>
extern void w07_release_css_transients(void);
extern void w07_release_layout_transients(void);
#define LIMIT (256u*1024u)
#define CHECK(c) do { if (!(c)) { fprintf(stderr,"H01 FAIL %s:%d: %s\n",__FILE__,__LINE__,#c); exit(2); } } while(0)
static int num(const char *s,int min,int max){
    char *e;errno=0;long n=strtol(s,&e,10);CHECK(!errno&&e!=s&&!*e&&n>=min&&n<=max);return (int)n;
}
static char *readbytes(size_t n){
    CHECK(n<=LIMIT);char *s=malloc(n+1);CHECK(s);
    CHECK(fread(s,1,n,stdin)==n);s[n]=0;return s;
}
static void hex(const char *s){
    while(*s){CHECK(printf("%02x",(unsigned char)*s++)==2);}
}
static gboolean rel_has_sheet(const char *rel){
    if(!rel)return FALSE;
    while(*rel){while(*rel&&g_ascii_isspace(*rel))rel++;const char *start=rel;
        while(*rel&&!g_ascii_isspace(*rel))rel++;
        if((rel-start)==10&&!g_ascii_strncasecmp(start,"stylesheet",10))return TRUE;
    }return FALSE;
}
static char *fetch_css(const char *href){
    if(!href||!*href||strlen(href)>2048)return NULL;
    CHECK(printf("CSS ")>0);hex(href);CHECK(puts("")>=0);CHECK(!fflush(stdout));
    char line[40];CHECK(fgets(line,sizeof line,stdin));char *end;errno=0;
    long n=strtol(line,&end,10);CHECK(!errno&&end!=line&&*end=='\n'&&n>=-1&&n<=LIMIT);
    return n<0?NULL:readbytes((size_t)n);
}
static void add_css(GPtrArray *sheets,const char *css,const char *media){
    if(!css||sheets->len>=32)return;
    char *lower=g_ascii_strdown(css,-1);
    if(strstr(lower,"@import")){fprintf(stderr,"H01: @import not supported; sheet omitted\n");g_free(lower);return;}
    g_free(lower);
    char *wrapped=NULL;
    if(media&&*media){wrapped=g_strdup_printf("@media %s { %s }",media,css);css=wrapped;}
    ns_css_stylesheet *sh=ns_css_stylesheet_parse(css,-1);
    if(sh)g_ptr_array_add(sheets,sh);
    g_free(wrapped);
}
static void collect(ns_node *doc,GPtrArray *sheets){
    unsigned linked=0;
    for(ns_node *n=doc;n;){
        if(ns_node_is_tag(n,NS_TAG_LINK)&&rel_has_sheet(ns_element_get_attr(n,"rel"))&&linked++<32){
            char *body=fetch_css(ns_element_get_attr(n,"href"));
            add_css(sheets,body,ns_element_get_attr(n,"media"));free(body);
        }
        if(ns_node_is_tag(n,NS_TAG_STYLE)){
            const char *type=ns_element_get_attr(n,"type");
            if(!type||!*type||!g_ascii_strcasecmp(type,"text/css"))
                add_css(sheets,ns_css_style_element_text_shared(n,NULL),ns_element_get_attr(n,"media"));
        }
        if(n->first_child){n=n->first_child;continue;}
        while(n!=doc&&!n->next_sibling)n=n->parent;
        if(n==doc)break;n=n->next_sibling;
    }
}
static void pixels(gfx_surface_t *s,int w,int h){
    gfx_surface_flush(s);unsigned char *data=gfx_image_surface_get_data(s);
    int stride=gfx_image_surface_get_stride(s);
    unsigned char row[800*3];
    for(int y=0;y<h;y++){
        for(int x=0;x<w;x++){uint32_t v;memcpy(&v,data+(size_t)y*stride+4*x,4);
            row[x*3]=v>>16;row[x*3+1]=v>>8;row[x*3+2]=v;}
        CHECK(fwrite(row,1,(size_t)w*3,stdout)==(size_t)w*3);
    }
}
int main(int argc,char **argv){
    CHECK(argc==7);
    int w=num(argv[1],1,800),h=num(argv[2],1,600),scroll=num(argv[3],0,20000);
    int hx=num(argv[4],-1,799),hy=num(argv[5],-1,599),len=num(argv[6],0,LIMIT);
    CHECK((hx==-1&&hy==-1)||(hx>=0&&hy>=0&&hx<w&&hy<h));
    char *source=readbytes(len);
    setenv("NS_NO_INCR_RESTYLE","1",1);
    ns_node *doc=ns_html_parse_with_scripting(source,len,FALSE);CHECK(doc);
    free(source);ns_node_own_strings_deep(doc);ns_node_attach_backing(doc,NULL,NULL);
    ns_css_set_viewport(w,h);ns_paint_register_font_oracle();
    ns_css_relayout_enter();ns_css_set_doc_base(NULL);ns_css_style_element_cache_begin();
    GPtrArray *sheets=g_ptr_array_new();collect(doc,sheets);
    GHashTable *styles=ns_css_compute_scoped(doc,(const ns_css_stylesheet *const *)sheets->pdata,NULL,sheets->len);CHECK(styles);
    ns_css_relayout_leave();
    ns_box *root=ns_layout_build(doc,styles,w,NULL,0,0,NULL,NULL);CHECK(root);
    double bottom=ns_box_max_bottom(root,h);
    int doc_h=isfinite(bottom)?(int)fmin(20000,fmax(h,ceil(bottom))):h;
    if(scroll>doc_h-h)scroll=doc_h-h;
    for(guint i=0;i<sheets->len;i++)ns_css_stylesheet_free(g_ptr_array_index(sheets,i));
    g_ptr_array_free(sheets,TRUE);
    w07_release_layout_transients();w07_release_css_transients();
    if(hx>=0){
        ns_box_set_hit_viewport(0,scroll);
        const char *href=ns_box_hit_link(root,hx,hy+scroll);
        CHECK(printf("READY %d %d ",doc_h,scroll)>0);
        if(href&&*href&&strlen(href)<=2048)hex(href);else CHECK(putchar('-')!=EOF);
        CHECK(puts("")>=0);
    }else{
        gfx_surface_t *surface=gfx_image_surface_create(GFX_FORMAT_ARGB32,w,h);
        CHECK(gfx_surface_status(surface)==GFX_STATUS_SUCCESS);
        gfx_t *g=gfx_create(surface);CHECK(gfx_status(g)==GFX_STATUS_SUCCESS);
        gfx_set_source_rgb(g,1,1,1);gfx_paint(g);
        ns_paint_set_js(NULL);ns_paint_set_anim(NULL);
        ns_paint_set_device_viewport(0,0,w,h);
        gfx_translate(g,0,-scroll);
        ns_paint(g,root,NULL);CHECK(gfx_status(g)==GFX_STATUS_SUCCESS);
        CHECK(printf("READY %d %d -\n",doc_h,scroll)>0);
        pixels(surface,w,h);gfx_destroy(g);gfx_surface_destroy(surface);
    }
    CHECK(!fflush(stdout));
    ns_box_free(root);g_hash_table_destroy(styles);ns_node_free(doc);ns_css_stylesheet_cache_drop();
    return 0;
}
