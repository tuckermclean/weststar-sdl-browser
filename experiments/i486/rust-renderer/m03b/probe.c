/* Actual CSS lifetime test, including reuse of freed heap blocks. */
#include "html.h"
#include "dom.h"
#include "css.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#define CHECK(x) do {if (!(x)) {fprintf(stderr,"M03B_PROBE_FAIL %d %s\n",__LINE__,#x);exit(1);}}while(0)
extern void m03_style_stats(const char *);
extern void w07_release_css_transients(void);
static ns_style *style(GHashTable *styles,ns_node *doc,const char *id)
{
    ns_node *n=ns_node_find_by_id(doc,id);
    CHECK(n);
    ns_style *s=g_hash_table_lookup(styles,n);
    CHECK(s && s->values);
    return s;
}
static double font(ns_style *s)
{
    const ns_css_value *v=s->values[NS_CSS_FONT_SIZE];
    CHECK(v && v->kind==NS_CSS_V_LENGTH && v->u.length.unit==NS_CSS_UNIT_PX);
    return v->u.length.v;
}

/* Snapshot every computed property's serialization, including pseudo styles
 * and layer metadata, before dropping rule graphs. No pointer addresses in
 * the fingerprint. The entire style map remains intact. */
static uint64_t mix(uint64_t h, unsigned v)
{
    return (h ^ v) * UINT64_C(1099511628211);
}
static uint64_t mixstr(uint64_t h,const char *s)
{
    if (!s) return mix(h,256);
    for (;*s;s++) h=mix(h,(unsigned char)*s);
    return mix(h,257);
}
static uint64_t style_hash(uint64_t h,const ns_style *s)
{
    if (!s) return mix(h,258);
    h=mix(h,s->display.box);h=mix(h,s->display.outer);
    h=mix(h,s->display.inner);h=mix(h,s->display.internal);
    h=mix(h,s->display.list_item);h=mix(h,s->specified_inline);
    h=mix(h,s->currentcolor_bits);
    for(int i=0;i<NS_CSS_PROP_COUNT;i++){
        const ns_css_value *v=s->values[i];
        h=mix(h,(unsigned)i);
        if(!v){h=mix(h,259);continue;}
        char *serial=ns_css_value_serialize(v);
        h=mixstr(h,serial);g_free(serial);
        for(const ns_css_value *layer=v;layer;layer=layer->next_layer){
            h=mix(h,(unsigned)layer->kind);h=mixstr(h,layer->specified);
            h=mixstr(h,layer->image_set_text);
        }
    }
    const ns_style *ps[]={s->before,s->after,s->first_letter,s->first_line,
        s->placeholder,s->selection,s->marker,s->backdrop,s->file_selector_button,s->progress_value};
    for(unsigned i=0;i<sizeof(ps)/sizeof(ps[0]);i++)h=style_hash(h,ps[i]);
    return h;
}
static uint64_t map_hash(GHashTable *styles)
{
    GHashTableIter it;gpointer v;
    uint64_t h=UINT64_C(1469598103934665603);
    g_hash_table_iter_init(&it,styles);
    while(g_hash_table_iter_next(&it,NULL,&v))h=style_hash(h,v);
    return h;
}
int main(void)
{
    static const char html[]=
        "<!doctype html><html><body><div>"
        "<p id='a' class='same'>A</p><p id='b' class='same'>B</p>"
        "<p id='c' class='same other' style='letter-spacing:1px'>C</p></div>"
        "<section class='red'><span id='r'>R</span></section>"
        "<section class='blue'><span id='b2'>B</span></section>"
        "<div id='contents' class='unbox'>Visible</div><img id='replaced' class='unbox'>"
        "</body></html>";
    static const char css[]=
        ".same{font-size:16px;color:green;background-image:linear-gradient(red,blue);transform:translateX(2px);max-width:calc(50% - 2px)}.same::before{content:'prefix';color:red}"
        ".other{font-size:24px}.red{--fg:#ff0000}.blue{--fg:#0000ff}"
        "section span{color:var(--fg)}.unbox{display:contents}";
    setenv("NS_NO_INCR_RESTYLE","1",1);
    ns_node *doc=ns_html_parse_with_scripting(html,-1,FALSE);CHECK(doc);
    ns_css_set_viewport(800,480);
    ns_css_stylesheet *sheet=ns_css_stylesheet_parse(css,-1);CHECK(sheet);
    const ns_css_stylesheet *sheets[]={sheet};
    GHashTable *styles=ns_css_compute_scoped(doc,sheets,NULL,1);CHECK(styles);
    uint64_t before=map_hash(styles);
    ns_css_stylesheet_free(sheet);sheet=NULL;
    CHECK(map_hash(styles)==before);
    w07_release_css_transients();
    /* Encourage reuse of freed stylesheet nodes and values. Keep all blocks
     * allocated while checking, so stale references can't rely on heap data
     * merely remaining untouched. */
    unsigned char *blocks[768];
    for(unsigned i=0;i<sizeof(blocks)/sizeof(blocks[0]);i++){
        size_t n=32+(i*137)%2048;
        blocks[i]=malloc(n);CHECK(blocks[i]);
        volatile unsigned char *p=blocks[i];
        for(size_t j=0;j<n;j++)p[j]=0xa5;
    }
    CHECK(map_hash(styles)==before);
    puts("M03B stylesheet and cache release preserved computed value fingerprints");

    ns_style *a=style(styles,doc,"a"),*b=style(styles,doc,"b"),*c=style(styles,doc,"c");
    CHECK(a!=b && a->values==b->values && ns_css_style_equal(a,b));
    CHECK(a->before && b->before && a->before!=b->before && a->before->values==b->before->values);
    CHECK(c->values!=a->values && font(a)==16 && font(b)==16 && font(c)==24);
    const ns_css_value *r=style(styles,doc,"r")->values[NS_CSS_COLOR];
    const ns_css_value *bl=style(styles,doc,"b2")->values[NS_CSS_COLOR];
    CHECK(r && bl && r->kind==NS_CSS_V_COLOR && bl->kind==NS_CSS_V_COLOR);
    CHECK(r->u.color.r==255 && r->u.color.b==0 && bl->u.color.r==0 && bl->u.color.b==255);
    CHECK(ns_display_is_contents(ns_css_display_of(style(styles,doc,"contents"))));
    CHECK(ns_display_is_none(ns_css_display_of(style(styles,doc,"replaced"))));
    m03_style_stats("probe_before");
    ns_css_style_scale_font_size(a,2);
    CHECK(a->values!=b->values && font(a)==32 && font(b)==16);
    CHECK(font(c)==24);
    m03_style_stats("probe_after");
    for(unsigned i=0;i<sizeof(blocks)/sizeof(blocks[0]);i++)free(blocks[i]);
    g_hash_table_destroy(styles);
    ns_node_free(doc);
    w07_release_css_transients();
    m03_style_stats("probe_cleanup");
    puts("M03B_PROBE_OK");
    return 0;
}
