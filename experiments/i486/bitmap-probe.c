/* SPDX-License-Identifier: GPL-3.0-or-later */
#include "ns_pango.h"
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#define U NS_PANGO_SCALE
#define CHECK(x) do{if(!(x)){fprintf(stderr,"FAIL line %d: %s\n",__LINE__,#x);exit(1);}}while(0)
static uint32_t px(gfx_surface_t *s,int x,int y){uint32_t v;memcpy(&v,gfx_image_surface_get_data(s)+y*gfx_image_surface_get_stride(s)+4*x,4);return v;}
static void clear(gfx_t *g){gfx_set_source_rgb(g,1,1,1);gfx_paint(g);gfx_set_source_rgb(g,0,0,0);}
static void at(gfx_t *g,NsPangoLayout *l,int x,int y){gfx_new_path(g);gfx_move_to(g,x,y);ns_pango_gfx_show_layout(g,l);CHECK(gfx_status(g)==GFX_STATUS_SUCCESS);}
int main(void){
    gfx_surface_t *s=gfx_image_surface_create(GFX_FORMAT_ARGB32,160,96);CHECK(gfx_surface_status(s)==GFX_STATUS_SUCCESS);
    gfx_t *g=gfx_create(s);CHECK(gfx_status(g)==GFX_STATUS_SUCCESS);
    NsPangoLayout *l=ns_pango_gfx_create_layout(g);
    NsPangoFontDescription *d=ns_pango_font_description_new();
    ns_pango_font_description_set_absolute_size(d,16*U);ns_pango_layout_set_font_description(l,d);
    NsPangoFontMetrics *m=ns_pango_context_get_metrics(ns_pango_layout_get_context(l),d,NULL);
    CHECK(ns_pango_font_metrics_get_ascent(m)==12*U);CHECK(ns_pango_font_metrics_get_descent(m)==4*U);CHECK(ns_pango_font_metrics_get_approximate_char_width(m)==8*U);ns_pango_font_metrics_unref(m);
    ns_pango_layout_set_text(l,"AB CD",-1);ns_pango_layout_set_width(l,24*U);ns_pango_layout_set_wrap(l,NS_PANGO_WRAP_WORD_CHAR);
    CHECK(ns_pango_layout_get_line_count(l)==2);
    NsPangoLayoutLine *line=ns_pango_layout_get_line_readonly(l,0);CHECK(line->start_index==0&&line->length==3);
    line=ns_pango_layout_get_line_readonly(l,1);CHECK(line->start_index==3&&line->length==2);
    int w,h;ns_pango_layout_get_pixel_size(l,&w,&h);CHECK(w==24&&h==32);CHECK(ns_pango_layout_get_baseline(l)==12*U);
    NsPangoLayoutIter *it=ns_pango_layout_get_iter(l);CHECK(ns_pango_layout_iter_get_baseline(it)==12*U);CHECK(ns_pango_layout_iter_next_line(it));CHECK(ns_pango_layout_iter_get_baseline(it)==28*U);CHECK(!ns_pango_layout_iter_next_line(it));ns_pango_layout_iter_free(it);
    ns_pango_layout_set_width(l,-1);ns_pango_layout_set_text(l,"A\xc3\xa9Z",-1);
    ns_pango_layout_get_pixel_size(l,&w,&h);CHECK(w==24&&h==16);
    NsPangoRectangle p;ns_pango_layout_index_to_pos(l,3,&p);CHECK(p.x==16*U&&p.width==8*U);
    int index,trailing;CHECK(ns_pango_layout_xy_to_index(l,9*U,3*U,&index,&trailing));CHECK(index==1&&trailing==0);
    ns_pango_layout_set_text(l,"A\n",-1);CHECK(ns_pango_layout_get_line_count(l)==2);
    ns_pango_layout_set_text(l,"A",-1);clear(g);at(g,l,8,8);
    /* Independently recorded upstream A, 8x16 regular BDF rows. */
    const unsigned char golden[]={0,0,0x3c,0x42,0x42,0x42,0x42,0x7e,0x42,0x42,0x42,0x42,0,0,0,0};
    for(int y=0;y<16;y++)for(int x=0;x<8;x++)CHECK(px(s,8+x,8+y)==((golden[y]&(0x80>>x))?0xff000000u:0xffffffffu));
    CHECK(px(s,7,10)==0xffffffffu&&px(s,16,10)==0xffffffffu);
    ns_pango_layout_set_text(l,"R",-1);ns_pango_font_description_set_weight(d,NS_PANGO_WEIGHT_BOLD);ns_pango_layout_set_font_description(l,d);at(g,l,24,8);
    const unsigned char bold[]={0,0,0xfc,0xc6,0xc6,0xc6,0xc6,0xfc,0xf0,0xd8,0xcc,0xc6,0,0,0,0};
    for(int y=0;y<16;y++)for(int x=0;x<8;x++)CHECK(px(s,24+x,8+y)==((bold[y]&(0x80>>x))?0xff000000u:0xffffffffu));
    ns_pango_font_description_set_weight(d,NS_PANGO_WEIGHT_NORMAL);ns_pango_font_description_set_style(d,NS_PANGO_STYLE_ITALIC);ns_pango_layout_set_font_description(l,d);ns_pango_layout_set_text(l,"A",-1);at(g,l,40,8);
    CHECK(px(s,44,10)==0xff000000u);CHECK(px(s,42,10)==0xffffffffu);
    ns_pango_font_description_set_style(d,NS_PANGO_STYLE_NORMAL);ns_pango_font_description_set_absolute_size(d,32*U);ns_pango_layout_set_font_description(l,d);ns_pango_layout_get_pixel_size(l,&w,&h);CHECK(w==16&&h==32);
    gfx_save(g);gfx_rectangle(g,60,8,8,32);gfx_clip(g);at(g,l,60,8);gfx_restore(g);CHECK(px(s,64,12)==0xff000000u&&px(s,68,12)==0xffffffffu);
    ns_pango_font_description_set_absolute_size(d,16*U);ns_pango_layout_set_font_description(l,d);ns_pango_layout_set_text(l,"Hello, caf\xc3\xa9!",-1);at(g,l,8,48);
    FILE *f=fopen("out/bitmap.ppm","wb");CHECK(f);fprintf(f,"P6\n160 96\n255\n");for(int y=0;y<96;y++)for(int x=0;x<160;x++){uint32_t v=px(s,x,y);unsigned char b[]={v>>16,v>>8,v};CHECK(fwrite(b,1,3,f)==3);}CHECK(!fclose(f));
    ns_pango_font_description_free(d);ns_pango_layout_unref(l);gfx_destroy(g);gfx_surface_destroy(s);
    puts("PASS W04a bitmap text: metrics, wrapping, UTF-8 offsets, regular/bold golden pixels, italic, scaling and clip");return 0;
}
