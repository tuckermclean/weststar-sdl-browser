/* Actual cascade, not a mock allocation test. */
#include "html.h"
#include "dom.h"
#include "css.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#define CHECK(x) do {if (!(x)) {fprintf(stderr,"M03_PROBE_FAIL %d %s\n",__LINE__,#x);exit(1);}}while(0)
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
int main(void)
{
    static const char html[]=
        "<!doctype html><html><body><div>"
        "<p id='a' class='same'>A</p><p id='b' class='same'>B</p>"
        "<p id='c' class='same other'>C</p></div>"
        "<section class='red'><span id='r'>R</span></section>"
        "<section class='blue'><span id='b2'>B</span></section>"
        "<div id='contents' class='unbox'>Visible</div><img id='replaced' class='unbox'>"
        "</body></html>";
    static const char css[]=
        ".same{font-size:16px;color:green}.same::before{content:'prefix';color:red}"
        ".other{font-size:24px}.red{--fg:#ff0000}.blue{--fg:#0000ff}"
        "section span{color:var(--fg)}.unbox{display:contents}";
    setenv("NS_NO_INCR_RESTYLE","1",1);
    ns_node *doc=ns_html_parse_with_scripting(html,-1,FALSE);CHECK(doc);
    ns_css_set_viewport(800,480);
    ns_css_stylesheet *sheet=ns_css_stylesheet_parse(css,-1);CHECK(sheet);
    const ns_css_stylesheet *sheets[]={sheet};
    GHashTable *styles=ns_css_compute_scoped(doc,sheets,NULL,1);CHECK(styles);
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
    ns_css_stylesheet_free(sheet);
    g_hash_table_destroy(styles);
    ns_node_free(doc);
    w07_release_css_transients();
    m03_style_stats("probe_cleanup");
    puts("M03_PROBE_OK");
    return 0;
}
