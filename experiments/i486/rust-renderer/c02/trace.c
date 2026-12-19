/* Separate research binary. Never linked into production worker. */
#include "dom.h"
#include "css.h"
#include "layout.h"
#include <stdio.h>
#include <string.h>
#include <math.h>
#define CAP 128
static const char *props[] = {
    "display","position","float","font-style","font-size","font-weight",
    "text-align","white-space","box-sizing","overflow-x","overflow-y",
    "flex-direction","align-items","justify-content","z-index",
    "color","background-color","visibility","width","height","min-width","max-width",
    "line-height","grid-template-columns","grid-template-rows","column-gap","row-gap"
};
static void hexstr(const char *s) {
    if (!s || !*s || strlen(s)>512) { fputc('-',stderr);return; }
    for (const unsigned char *p=(const unsigned char*)s;*p;++p) fprintf(stderr,"%02x",(unsigned)*p);
}
void c02_trace(const ns_node *doc,GHashTable *styles,const ns_box *root) {
    const ns_node *n=doc;
    unsigned count=0;
    while(n && count<CAP) {
        if(n->kind==NS_NODE_ELEMENT){
            const char *id=ns_element_get_attr(n,"id");
            if(id && *id && strlen(id)<=128){
                const ns_style *s=g_hash_table_lookup(styles,n);
                const ns_box *b=ns_box_find(root,n);
                double x=0,y=0,w=0,h=0;
                const char *mode="none";
                if(b){ns_box_border_rect(b,&x,&y,&w,&h);mode="box";}
                else if(ns_box_inline_rect_for_dom(root,n,&x,&y,&w,&h))mode="inline";
                if(!isfinite(x)||!isfinite(y)||!isfinite(w)||!isfinite(h)) {mode="invalid";x=y=w=h=0;}
                fprintf(stderr,"C02_NODE ");hexstr(id);fputc(' ',stderr);hexstr(n->name);
                fprintf(stderr," %s %.4f %.4f %.4f %.4f\n",mode,x,y,w,h);
                if(s)for(unsigned i=0;i<sizeof props/sizeof props[0];++i){
                    int p=ns_css_prop_id(props[i]);
                    char *v=(p>=0 && p<NS_CSS_PROP_COUNT && s->values[p])?ns_css_value_serialize(s->values[p]):NULL;
                    fprintf(stderr,"C02_STYLE ");hexstr(id);fprintf(stderr," %s ",props[i]);hexstr(v);fputc('\n',stderr);
                    g_free(v);
                }
                ++count;
            }
        }
        if(n->first_child){n=n->first_child;continue;}
        while(n && n!=doc && !n->next_sibling)n=n->parent;
        if(!n||n==doc)break;
        n=n->next_sibling;
    }
    fprintf(stderr,"C02_END %u\n",count);
}
