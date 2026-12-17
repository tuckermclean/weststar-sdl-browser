/* SPDX-License-Identifier: GPL-3.0-or-later */
#include "ns_pango.h"
#include <stdlib.h>
#include <stdio.h>
#define U NS_PANGO_SCALE
#define CHECK(x) do{if(!(x)){fprintf(stderr,"FAIL %d: %s\n",__LINE__,#x);exit(1);}}while(0)
static void attr(NsPangoAttrList *l,NsPangoAttribute *a,unsigned start,unsigned end){a->start_index=start;a->end_index=end;ns_pango_attr_list_insert(l,a);}
int main(void){
    NsPangoLayout *l=ns_pango_gfx_create_layout(NULL);NsPangoAttrList *a=ns_pango_attr_list_new();
    ns_pango_layout_set_text(l,"ABC",-1);attr(a,ns_pango_attr_size_new_absolute(32*U),1,2);
    attr(a,ns_pango_attr_letter_spacing_new(2*U),2,3);ns_pango_layout_set_attributes(l,a);ns_pango_attr_list_unref(a);
    int w,h;ns_pango_layout_get_pixel_size(l,&w,&h);CHECK(w==34&&h==32);
    NsPangoRectangle p;ns_pango_layout_index_to_pos(l,2,&p);CHECK(p.x==24*U&&p.width==10*U);
    CHECK(ns_pango_layout_get_baseline(l)==24*U);
    a=ns_pango_attr_list_new();NsPangoRectangle shape={0,-20*U,30*U,22*U};
    attr(a,ns_pango_attr_shape_new(&shape,&shape),1,4);
    ns_pango_layout_set_text(l,"A\xef\xbf\xbc" "B",-1);ns_pango_layout_set_attributes(l,a);ns_pango_attr_list_unref(a);
    ns_pango_layout_get_pixel_size(l,&w,&h);CHECK(w==46&&h==24);CHECK(ns_pango_layout_get_baseline(l)==20*U);
    ns_pango_layout_index_to_pos(l,4,&p);CHECK(p.x==38*U);
    ns_pango_layout_set_attributes(l,NULL);ns_pango_layout_set_text(l,"A\nB",-1);
    ns_pango_layout_set_line_spacing(l,1.5);ns_pango_layout_get_pixel_size(l,&w,&h);CHECK(w==8&&h==40);
    NsPangoLayoutIter *it=ns_pango_layout_get_iter(l);CHECK(ns_pango_layout_iter_get_baseline(it)==12*U);CHECK(ns_pango_layout_iter_next_line(it));CHECK(ns_pango_layout_iter_get_baseline(it)==36*U);ns_pango_layout_iter_free(it);
    ns_pango_layout_set_line_spacing(l,0);ns_pango_layout_set_text(l,"A\tB",-1);NsPangoTabArray *t=ns_pango_tab_array_new(1,1);ns_pango_tab_array_set_tab(t,0,NS_PANGO_TAB_LEFT,24);ns_pango_layout_set_tabs(l,t);ns_pango_tab_array_free(t);ns_pango_layout_get_pixel_size(l,&w,&h);CHECK(w==32&&h==16);
    ns_pango_layout_set_tabs(l,NULL);ns_pango_layout_set_text(l,"AB",-1);ns_pango_layout_set_indent(l,5*U);ns_pango_layout_get_pixel_size(l,&w,&h);CHECK(w==21);ns_pango_layout_index_to_pos(l,0,&p);CHECK(p.x==5*U);
    ns_pango_layout_unref(l);puts("PASS W04b range metrics, inline shape, line spacing, tab stops, indent");return 0;
}
