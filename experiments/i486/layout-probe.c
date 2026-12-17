/* SPDX-License-Identifier: GPL-3.0-or-later */
#include "html.h"
#include "css.h"
#include "layout.h"
#include "paint.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#define CHECK(x) do{if(!(x)){fprintf(stderr,"FAIL %d: %s\n",__LINE__,#x);exit(1);}}while(0)
static const ns_box *box(const ns_box *root,ns_node *doc,const char *id){
    const ns_node *n=ns_node_find_by_id(doc,id);CHECK(n);const ns_box *b=ns_box_find(root,n);CHECK(b);return b;
}
static void equal(const char *name,double actual,double expected){fprintf(stderr,"%s actual=%g expected=%g\n",name,actual,expected);CHECK(fabs(actual-expected)<0.1);}
int main(void){
    const char *html="<!doctype html><html><body><div id='outer'><div id='a'>Alpha</div><div id='b'>Beta <b>bold</b></div></div><div id='flex'><div id='left'></div><div id='right'></div></div></body></html>";
    const char *css="html,body{margin:0;padding:0;font:16px monospace;}#outer{width:200px;padding:10px;}#a{width:100px;height:24px;}#b{width:80px;height:32px;}#flex{display:flex;width:200px;gap:10px;}#left,#right{flex:none;width:50px;height:20px;}";
    ns_node *doc=ns_html_parse_with_scripting(html,-1,FALSE);CHECK(doc);
    ns_css_set_viewport(640,480);
    ns_paint_register_font_oracle();
    const ns_css_stylesheet *sheet=ns_css_merged_styles_cached(css,-1,NULL);CHECK(sheet);
    const ns_css_stylesheet *sheets[]={sheet};
    GHashTable *styles=ns_css_compute_scoped(doc,sheets,NULL,1);CHECK(styles);
    ns_box *root=ns_layout_build(doc,styles,640,NULL,0,0,NULL,NULL);CHECK(root);
    const ns_box *outer=box(root,doc,"outer"),*a=box(root,doc,"a"),*b=box(root,doc,"b"),*left=box(root,doc,"left"),*right=box(root,doc,"right");
    equal("outer border width",ns_box_border_width(outer),220);
    equal("a content width",a->content_width,100);equal("a content height",a->content_height,24);
    equal("b content width",b->content_width,80);equal("b content height",b->content_height,32);
    equal("block stack delta",b->y-a->y,24);
    equal("flex left width",left->content_width,50);equal("flex right width",right->content_width,50);
    equal("flex horizontal delta",right->x-left->x,60);equal("flex row y",right->y-left->y,0);
    ns_box_free(root);g_hash_table_destroy(styles);ns_node_free(doc);ns_css_stylesheet_cache_drop();
    puts("PASS W05 native Weststar box geometry: block stacking, padding, fixed sizes, flex gap and inline text");return 0;
}
