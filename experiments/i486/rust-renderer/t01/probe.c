/* Independent metric and layout checks; no reference to generated atlas. */
#include "ns_pango.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define U NS_PANGO_SCALE
#define CHECK(x) do{if(!(x)){fprintf(stderr,"T01 FAIL line %d: %s\n",__LINE__,#x);exit(1);}}while(0)
static int width(NsPangoLayout *l,const char *s){int w,h;ns_pango_layout_set_text(l,s,-1);ns_pango_layout_get_size(l,&w,&h);return w;}
int main(void){
    NsPangoLayout *l=ns_pango_gfx_create_layout(NULL);
    NsPangoFontDescription *d=ns_pango_font_description_new();
    ns_pango_font_description_set_absolute_size(d,16*U);
    for(int i=0;i<3;i++){
        ns_pango_font_description_set_family(d,i==0?"serif":i==1?"sans-serif":"monospace");
        ns_pango_layout_set_font_description(l,d);
        int narrow=width(l,"iiii"),wide=width(l,"WWWW");
        if(i<2)CHECK(wide>narrow*2);else CHECK(wide==narrow);
        printf("T01 face %d narrow=%d wide=%d\n",i,narrow,wide);
    }
    ns_pango_font_description_set_family(d,"Times New Roman");
    ns_pango_layout_set_font_description(l,d);int serif=width(l,"The quick brown fox");
    ns_pango_font_description_set_family(d,"Arial");ns_pango_layout_set_font_description(l,d);
    int sans=width(l,"The quick brown fox");CHECK(serif!=sans);
    NsPangoRectangle capital,lower;
    width(l,"H");ns_pango_layout_get_pixel_extents(l,&capital,NULL);
    width(l,"x");ns_pango_layout_get_pixel_extents(l,&lower,NULL);
    CHECK(capital.height>lower.height&&lower.height>0);
    CHECK(ns_pango_layout_get_baseline(l)>0);
    ns_pango_layout_set_text(l,"one two three four five six seven",-1);
    ns_pango_layout_set_width(l,90*U);ns_pango_layout_set_wrap(l,NS_PANGO_WRAP_WORD_CHAR);
    ns_pango_layout_set_justify(l,1);
    CHECK(ns_pango_layout_get_line_count(l)>1);
    NsPangoLayoutLine *p=ns_pango_layout_get_line_readonly(l,0);
    NsPangoRectangle r;ns_pango_layout_line_get_extents(p,NULL,&r);CHECK(r.width==90*U);
    int x;ns_pango_layout_line_index_to_x(p,p->start_index+p->length,0,&x);CHECK(x==r.width);
    p=ns_pango_layout_get_line_readonly(l,ns_pango_layout_get_line_count(l)-1);
    ns_pango_layout_line_get_extents(p,NULL,&r);CHECK(r.width<90*U);
    ns_pango_layout_set_justify(l,0);ns_pango_layout_set_width(l,-1);
    ns_pango_font_description_set_absolute_size(d,0);
    ns_pango_layout_set_font_description(l,d);CHECK(width(l,"zero")==0);
    ns_pango_font_description_set_absolute_size(d,300*U);
    ns_pango_layout_set_font_description(l,d);CHECK(width(l,"large")>0);
    ns_pango_font_description_set_absolute_size(d,16*U);
    ns_pango_layout_set_font_description(l,d);
    ns_pango_layout_set_height(l,-2);ns_pango_layout_set_ellipsize(l,NS_PANGO_ELLIPSIZE_END);
    int w_only=width(l,"W");
    NsPangoAttrList *attrs=ns_pango_attr_list_new();
    NsPangoAttribute *a=ns_pango_attr_size_new_absolute(0);a->start_index=0;a->end_index=1;ns_pango_attr_list_insert(attrs,a);
    ns_pango_layout_set_attributes(l,attrs);ns_pango_attr_list_unref(attrs);
    CHECK(width(l,"xW")==w_only);
    ns_pango_layout_index_to_pos(l,0,&r);CHECK(r.width==0);
    ns_pango_layout_set_attributes(l,NULL);
#ifdef T01_PAINT_PROBE
    gfx_surface_t *surface=gfx_image_surface_create(GFX_FORMAT_ARGB32,96,48);
    CHECK(gfx_surface_status(surface)==GFX_STATUS_SUCCESS);
    gfx_t *g=gfx_create(surface);CHECK(gfx_status(g)==GFX_STATUS_SUCCESS);
    gfx_set_source_rgb(g,1,1,1);gfx_paint(g);gfx_set_source_rgb(g,0,0,0);
    ns_pango_layout_set_text(l,"iW",-1);gfx_move_to(g,8,8);
    ns_pango_gfx_show_layout(g,l);gfx_surface_flush(surface);
    CHECK(gfx_status(g)==GFX_STATUS_SUCCESS);
    int ink=0;unsigned char *data=gfx_image_surface_get_data(surface);
    int stride=gfx_image_surface_get_stride(surface);
    for(int y=0;y<48;y++)for(int x=0;x<96;x++){
        uint32_t pixel;memcpy(&pixel,data+y*stride+x*4,4);
        if(pixel!=0xffffffffu){CHECK(x>=7&&x<40&&y>=7&&y<30);ink++;}
    }
    CHECK(ink>15);printf("T01 proportional glyph paint pixels=%d\n",ink);
    gfx_destroy(g);gfx_surface_destroy(surface);
#endif
    ns_pango_layout_unref(l);ns_pango_font_description_free(d);
    puts("PASS T01 proportional metrics, actual ink extents, alias mapping, justification, bounded sizes and graceful clamp fallback");
    return 0;
}
