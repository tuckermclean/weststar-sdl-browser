/* SPDX-License-Identifier: GPL-3.0-or-later
 * Real Weststar gfx and pinned Lexbor, not a complete browser. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#if HTML
#include <lexbor/html/html.h>
#endif
#if GFX
#include "gfx.h"
#endif
#define CHECK(x) do {if(!(x)){fprintf(stderr,"FAIL line %d: %s\n",__LINE__,#x);exit(1);}}while(0)
#if GFX
static uint32_t px(gfx_surface_t *s,int x,int y) {
 uint32_t v; memcpy(&v,gfx_image_surface_get_data(s)+y*gfx_image_surface_get_stride(s)+4*x,4);return v;
}
static void raster(void){
 gfx_surface_t *s=gfx_image_surface_create(GFX_FORMAT_ARGB32,640,480);
 CHECK(gfx_surface_status(s)==GFX_STATUS_SUCCESS);
 gfx_t *g=gfx_create(s); CHECK(gfx_status(g)==GFX_STATUS_SUCCESS);
 gfx_set_source_rgb(g,1,1,1);gfx_paint(g);
 gfx_set_source_rgb(g,0,0,1);gfx_rectangle(g,20,20,120,80);gfx_fill(g);
 gfx_pattern_t *p=gfx_pattern_create_linear(180,0,420,0);
 gfx_pattern_add_color_stop_rgb(p,0,1,0,0);gfx_pattern_add_color_stop_rgb(p,1,0,1,0);
 gfx_set_source(g,p);gfx_rectangle(g,180,20,240,80);gfx_fill(g);gfx_pattern_destroy(p);
 gfx_save(g);gfx_rectangle(g,20,140,200,200);gfx_clip(g);
 gfx_set_source_rgba(g,0,0,0,0.5);gfx_move_to(g,0,120);gfx_line_to(g,240,240);gfx_line_to(g,40,340);gfx_close_path(g);gfx_fill(g);gfx_restore(g);
 CHECK(gfx_status(g)==GFX_STATUS_SUCCESS);
 CHECK(px(s,0,0)==0xffffffffu);CHECK(px(s,50,50)==0xff0000ffu);
 CHECK(px(s,190,50)!=px(s,410,50));CHECK(px(s,100,240)!=0xffffffffu);CHECK(px(s,225,240)==0xffffffffu);
 FILE *f=fopen("out/probe.ppm","wb");CHECK(f);fprintf(f,"P6\n640 480\n255\n");
 for(int y=0;y<480;y++)for(int x=0;x<640;x++){uint32_t v=px(s,x,y);unsigned char b[]={v>>16,v>>8,v};CHECK(fwrite(b,1,3,f)==3);}CHECK(!fclose(f));
 gfx_destroy(g);gfx_surface_destroy(s);puts("PASS Weststar rasterizer: pixel assertions");
}
#endif
#if HTML
static void html(void){
 const lxb_char_t input[]="<!doctype html><title>Probe</title><p>Alpha &amp; Beta<p>Second paragraph<table><tr><td>Cell</table>";
 lxb_html_document_t *doc=lxb_html_document_create();CHECK(doc);
 CHECK(lxb_html_document_parse(doc,input,sizeof(input)-1)==LXB_STATUS_OK);
 lxb_html_body_element_t *body=lxb_html_document_body_element(doc);CHECK(body);
 size_t n=0;lxb_char_t *t=lxb_dom_node_text_content(lxb_dom_interface_node(body),&n);CHECK(t);
 char *copy=malloc(n+1);CHECK(copy);memcpy(copy,t,n);copy[n]=0;
 CHECK(strstr(copy,"Alpha & Beta"));CHECK(strstr(copy,"Second paragraph"));CHECK(strstr(copy,"Cell"));
 free(copy);lxb_html_document_destroy(doc);puts("PASS Lexbor: malformed markup and entity decoding");
}
#endif
int main(void){
#if HTML
 html();
#endif
#if GFX
 raster();
#endif
 puts("PASS subsystem probe, NOT full browser");return 0;
}
