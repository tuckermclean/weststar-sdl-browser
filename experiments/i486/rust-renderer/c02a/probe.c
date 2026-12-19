/* Independent attribute-merge regression. Uses the public text ABI. */
#include "ns_pango.h"
#include <stdio.h>
#include <stdlib.h>
#define U NS_PANGO_SCALE
#define CHECK(x) do{if(!(x)){fprintf(stderr,"C02A text FAIL line %d: %s\n",__LINE__,#x);return 1;}}while(0)
static int width(NsPangoLayout *l,const char *s){
    int w=0;ns_pango_layout_set_text(l,s,-1);ns_pango_layout_get_size(l,&w,NULL);return w;
}
static void apply(NsPangoLayout *l,NsPangoAttribute *a){
    NsPangoAttrList *list=ns_pango_attr_list_new();
    a->start_index=0;a->end_index=0xffffffffu;ns_pango_attr_list_insert(list,a);
    ns_pango_layout_set_attributes(l,list);ns_pango_attr_list_unref(list);
}
int main(void){
    NsPangoLayout *l=ns_pango_gfx_create_layout(NULL);
    NsPangoFontDescription *base=ns_pango_font_description_new();
    ns_pango_font_description_set_family(base,"serif");
    ns_pango_font_description_set_weight(base,NS_PANGO_WEIGHT_BOLD);
    ns_pango_font_description_set_style(base,NS_PANGO_STYLE_ITALIC);
    ns_pango_font_description_set_absolute_size(base,23*U);
    ns_pango_layout_set_font_description(l,base);
    int original=width(l,"iiiiWWWW");
    NsPangoFontDescription *partial=ns_pango_font_description_new();
    ns_pango_font_description_set_variations(partial,"normal");
    apply(l,ns_pango_attr_font_desc_new(partial));
    CHECK(width(l,"iiiiWWWW")==original);
    ns_pango_font_description_set_absolute_size(partial,0);
    apply(l,ns_pango_attr_font_desc_new(partial));
    CHECK(width(l,"iiiiWWWW")==0);
    ns_pango_font_description_set_absolute_size(partial,23*U);
    apply(l,ns_pango_attr_font_desc_new(partial));
    CHECK(width(l,"iiiiWWWW")==original);
    ns_pango_font_description_set_family(partial,"monospace");
    apply(l,ns_pango_attr_font_desc_new(partial));
    CHECK(width(l,"iiii")==width(l,"WWWW"));
    ns_pango_font_description_free(partial);ns_pango_font_description_free(base);
    ns_pango_layout_unref(l);puts("PASS C02A partial font descriptions preserve base fields and explicit overrides");
    return 0;
}
