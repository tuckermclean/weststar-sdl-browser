/* SPDX-License-Identifier: GPL-3.0-or-later */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include "html.h"
#include "dom.h"
#include "css.h"
#define CHECK(x) do { if (!(x)) { fprintf(stderr,"FAIL %s:%d: %s\n",__FILE__,__LINE__,#x); exit(1); } } while(0)
static const char fixture[] =
 "<!doctype html><html><head><title>Offline Weststar</title></head>"
 "<body><div id='outer' class='group'><p id='first' class='note'>Alpha &amp; Beta"
 "<p id='second' class='note'>Second</div>"
 "<noscript><p id='fallback'>Fallback</p></noscript>"
 "<script>document.write('should not execute')</script></body></html>";
static ns_node *dom_test(void) {
    ns_node *doc=ns_html_parse_with_scripting(fixture,-1,FALSE); CHECK(doc);
    CHECK(doc->flags & NS_NODE_SCRIPTING_DISABLED);
    ns_node *outer=ns_node_find_by_id(doc,"outer");
    ns_node *first=ns_node_find_by_id(doc,"first");
    ns_node *second=ns_node_find_by_id(doc,"second");
    ns_node *fallback=ns_node_find_by_id(doc,"fallback");
    CHECK(outer && first && second && fallback);
    CHECK(first->parent==outer && second->parent==outer);
    CHECK(first->next_sibling==second);
    CHECK(!strcmp(ns_element_get_attr(first,"class"),"note"));
    CHECK(first->first_child && first->first_child->kind==NS_NODE_TEXT);
    CHECK(!strcmp(first->first_child->text,"Alpha & Beta"));
    CHECK(ns_node_find_first_element(doc,"script"));
    puts("PASS W02 Weststar HTML adapter / DOM: tree recovery, IDs, entity, noscript");
    return doc;
}
#if TEST_CSS
static void check_color(const ns_style *style,unsigned r,unsigned g,unsigned b) {
    CHECK(style);
    const ns_css_value *v=style->values[NS_CSS_COLOR];
    CHECK(v && v->kind==NS_CSS_V_COLOR);
    CHECK(v->u.color.r==r && v->u.color.g==g && v->u.color.b==b);
}
static void check_width(const ns_style *style,double width) {
    CHECK(style);
    const ns_css_value *v=style->values[NS_CSS_WIDTH];
    CHECK(v && v->kind==NS_CSS_V_LENGTH);
    CHECK(v->u.length.unit==NS_CSS_UNIT_PX);
    fprintf(stderr,"width: expected %.2f, actual %.2f\n",width,v->u.length.v);
    CHECK(fabs(v->u.length.v-width)<0.01);
}
static void cascade_test(ns_node *doc) {
    const char *css=".note { color: #0000ff; width: 80px; }"
       "#outer > p.note { color: #ff0000 !important; }"
       "#first { color: #00ff00; }"
       "@media (min-width: 500px) { #first { width: 120px; } }"
       "#first + p { width: 90px; }";
    /* Weststar evaluates @media during parsing. Use its actual engine cache,
     * which records media predicates and invalidates on viewport changes. */
    ns_css_set_viewport(640,480);
    ns_css_stylesheet *sheet=ns_css_merged_styles_cached(css,-1,NULL); CHECK(sheet);
    const ns_css_stylesheet *sheets[]={sheet};
    ns_node *first=ns_node_find_by_id(doc,"first");
    ns_node *second=ns_node_find_by_id(doc,"second");
    GHashTable *styles=ns_css_compute_scoped(doc,sheets,NULL,1); CHECK(styles);
    ns_style *a=g_hash_table_lookup(styles,first),*b=g_hash_table_lookup(styles,second);
    check_color(a,255,0,0); check_color(b,255,0,0);
    check_width(a,120); check_width(b,90);
    g_hash_table_destroy(styles);
    ns_css_set_viewport(320,480);
    sheet=ns_css_merged_styles_cached(css,-1,NULL); CHECK(sheet);
    sheets[0]=sheet;
    styles=ns_css_compute_scoped(doc,sheets,NULL,1); CHECK(styles);
    a=g_hash_table_lookup(styles,first); b=g_hash_table_lookup(styles,second);
    check_color(a,255,0,0); check_width(a,80); check_width(b,90);
    g_hash_table_destroy(styles);
    ns_css_stylesheet_cache_drop();
    puts("PASS W03 actual Weststar cascade: specificity, important, child/sibling, media");
}
#endif
int main(void) {
    ns_node *doc=dom_test();
#if TEST_CSS
    cascade_test(doc);
#endif
    ns_node_free(doc);
    return 0;
}
