/* SPDX-License-Identifier: GPL-3.0-or-later */
#include "gfx.h"
#include "ns_pango.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define U NS_PANGO_SCALE
#define CHECK(x) do{if(!(x)){fprintf(stderr,"probe failed line %d: %s\n",__LINE__,#x);exit(1);}}while(0)
extern int m17_bitmap_fill(gfx_t *,const uint8_t *,int,int,int,double,double);
static uint32_t rng=0x486;
static unsigned next(void){rng=rng*1664525u+1013904223u;return rng>>16;}
static gfx_surface_t *surface(int height,int band){
    gfx_surface_t *s=gfx_image_surface_create(GFX_FORMAT_ARGB32,79,height);
    CHECK(gfx_surface_status(s)==GFX_STATUS_SUCCESS);
    gfx_surface_set_device_offset(s,0,-band);
    return s;
}
static void rectangles(gfx_t *g,const uint8_t *bits,int w,int h,int scale,double x,double y){
    int stride=(w+7)/8;
    for(int r=0;r<h;r++)for(int c=0;c<w;){
        if(!(bits[r*stride+c/8]&(128u>>(c%8)))){c++;continue;}
        int a=c;while(c<w&&(bits[r*stride+c/8]&(128u>>(c%8))))c++;
        gfx_rectangle(g,x+a*scale,y+r*scale,(c-a)*scale,scale);
    }
    gfx_fill(g);
}
static void same(gfx_surface_t *a,gfx_surface_t *b,int label){
    gfx_surface_flush(a);gfx_surface_flush(b);
    int stride=gfx_image_surface_get_stride(a),h=gfx_image_surface_get_height(a);
    CHECK(stride==gfx_image_surface_get_stride(b)&&h==gfx_image_surface_get_height(b));
    unsigned char *x=gfx_image_surface_get_data(a),*y=gfx_image_surface_get_data(b);
    for(int i=0;i<stride*h;i++)if(x[i]!=y[i]){
        fprintf(stderr,"pixel difference test=%d byte=%d reference=%u new=%u\n",label,i,x[i],y[i]);exit(1);
    }
}
static void init(gfx_t *g,int band,int mode){
    gfx_set_source_rgba(g,.17,.29,.61,.73);gfx_paint(g);
    gfx_translate(g,3,-4);
    if(mode%3==1){
        gfx_rectangle(g,4,band+3,65,24);gfx_clip(g);
    }else if(mode%3==2){
        gfx_arc(g,32,band+17,18.5,0,6.283185307179586);gfx_clip(g);
    }
    if(mode==3)gfx_translate(g,.25,.5);
    if(mode==4)gfx_rotate(g,.09);
    if(mode==5)gfx_set_operator(g,GFX_OPERATOR_SOURCE);
    if(mode==6){
        gfx_pattern_t *p=gfx_pattern_create_linear(0,0,79,40);
        gfx_pattern_add_color_stop_rgb(p,0,1,0,0);gfx_pattern_add_color_stop_rgb(p,1,0,1,0);
        gfx_set_source(g,p);gfx_pattern_destroy(p);
    }else gfx_set_source_rgba(g,.73,.23,.39,mode%2?.56:1);
}
static int bitmap_probe(void){
    unsigned direct=0,clipped=0,fallback=0;
    uint8_t bits[128];
    for(int i=0;i<720;i++){
        int w=1+next()%25,h=1+next()%25,scale=1+next()%4;
        int band=next()%60,rows=1+next()%35,mode=i%7;
        int x=(int)(next()%120)-28,y=band+(int)(next()%80)-32;
        for(int j=0;j<((w+7)/8)*h;j++)bits[j]=(uint8_t)next();
        gfx_surface_t *a=surface(rows,band),*b=surface(rows,band);
        gfx_t *ga=gfx_create(a),*gb=gfx_create(b);init(ga,band,mode);init(gb,band,mode);
        rectangles(ga,bits,w,h,scale,x,y);
        int r=m17_bitmap_fill(gb,bits,w,h,scale,x,y);
        if(mode>=3)CHECK(r==0);else CHECK(r!=0);
        if(!r){fallback++;rectangles(gb,bits,w,h,scale,x,y);}
        else if(r==1)direct++;
        else clipped++;
        CHECK(gfx_status(ga)==GFX_STATUS_SUCCESS&&gfx_status(gb)==GFX_STATUS_SUCCESS);
        same(a,b,i);gfx_destroy(ga);gfx_destroy(gb);gfx_surface_destroy(a);gfx_surface_destroy(b);
    }
    CHECK(direct>20&&clipped>20&&fallback>20);
    printf("M17_BITMAP_PROBE direct=%u clipped=%u fallback=%u\n",direct,clipped,fallback);
    return 0;
}
static void attr(NsPangoAttrList *a,NsPangoAttribute *x,unsigned i,unsigned j){
    x->start_index=i;x->end_index=j;ns_pango_attr_list_insert(a,x);
}
static void text(gfx_t *g,int band,int mode,int family,int px,int variant,int optimized){
    if(optimized)unsetenv("M17_SLOW_TEXT");else setenv("M17_SLOW_TEXT","1",1);
    init(g,band,mode);
    NsPangoLayout *l=ns_pango_gfx_create_layout(g);
    NsPangoFontDescription *d=ns_pango_font_description_new();
    ns_pango_font_description_set_family(d,family==0?"sans-serif":family==1?"serif":"monospace");
    ns_pango_font_description_set_absolute_size(d,px*U);
    ns_pango_font_description_set_style(d,variant%2?NS_PANGO_STYLE_ITALIC:NS_PANGO_STYLE_NORMAL);
    ns_pango_font_description_set_weight(d,variant%3?NS_PANGO_WEIGHT_BOLD:NS_PANGO_WEIGHT_NORMAL);
    ns_pango_layout_set_font_description(l,d);ns_pango_font_description_free(d);
    ns_pango_layout_set_width(l,71*U);
    ns_pango_layout_set_wrap(l,NS_PANGO_WRAP_WORD_CHAR);
    ns_pango_layout_set_alignment(l,NS_PANGO_ALIGN_CENTER);
    ns_pango_layout_set_line_spacing(l,variant%2?.82f:1.1f);
    ns_pango_layout_set_text(l,"Glyphs of the \303\251poque. WjQ\nBold italic g\nA raised decorated span with trailing text\nClip this final line!",-1);
    if(variant%4!=0){
        NsPangoAttrList *a=ns_pango_attr_list_new();
        attr(a,ns_pango_attr_rise_new(9*U),4,12);
        attr(a,ns_pango_attr_rise_new(-11*U),18,27);
        attr(a,ns_pango_attr_background_new(0xfefe,0x4350,0x8282),8,30);
        attr(a,ns_pango_attr_background_alpha_new(0x8888),8,30);
        attr(a,ns_pango_attr_foreground_new(0xc1c1,0x2a2a,0x1212),24,48);
        attr(a,ns_pango_attr_foreground_alpha_new(0x9999),24,48);
        attr(a,ns_pango_attr_underline_new(NS_PANGO_UNDERLINE_SINGLE),31,40);
        attr(a,ns_pango_attr_overline_new(NS_PANGO_OVERLINE_SINGLE),38,49);
        attr(a,ns_pango_attr_strikethrough_new(1),42,55);
        attr(a,ns_pango_attr_letter_spacing_new(-U/2),44,58);
        attr(a,ns_pango_attr_size_new_absolute(2*px*U),55,60);
        ns_pango_layout_set_attributes(l,a);ns_pango_attr_list_unref(a);
    }
    gfx_move_to(g,variant%2?4.25:4,variant%3?-2.5:0);
    if(variant%5==0){ns_pango_gfx_layout_path(g,l);gfx_fill(g);}
    else if(variant%5==1){ns_pango_gfx_show_layout_line(g,ns_pango_layout_get_line_readonly(l,0));}
    else ns_pango_gfx_show_layout(g,l);
    CHECK(gfx_status(g)==GFX_STATUS_SUCCESS);ns_pango_layout_unref(l);
}
int main(void){
    bitmap_probe();
    int n=0;
    for(int i=0;i<126;i++){
        int band=next()%180,rows=1+next()%37,mode=i%7,px=8+next()%27;
        if(i%19==0)px=52; /* exercise integer enlargement */
        gfx_surface_t *a=surface(rows,band),*b=surface(rows,band);
        gfx_t *ga=gfx_create(a),*gb=gfx_create(b);
        text(ga,band,mode,i%3,px,i,0);text(gb,band,mode,i%3,px,i,1);
        same(a,b,1000+i);n++;
        gfx_destroy(ga);gfx_destroy(gb);gfx_surface_destroy(a);gfx_surface_destroy(b);
    }
    unsetenv("M17_SLOW_TEXT");
    printf("M17_TEXT_PROBE exact=%d\n",n);
    return 0;
}
