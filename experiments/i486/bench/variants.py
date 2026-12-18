#!/usr/bin/env python3
"""Generate disposable variants; never patch the upstream working tree."""
from pathlib import Path
import sys
d=Path(sys.argv[1]);d.mkdir(parents=True,exist_ok=True)
def replace(s,old,new):
    assert s.count(old)==1, old
    return s.replace(old,new)
r=Path("experiments/i486/render.c").read_text()
io=replace(r,'''    for(int y=0;y<h;y++)for(int x=0;x<w;x++){
        uint32_t v;memcpy(&v,data+(size_t)y*stride+4*x,4);
        unsigned char rgb[]={v>>16,v>>8,v};CHECK(fwrite(rgb,1,3,f)==3);
    }''','''    unsigned char rgb[800*3];
    CHECK(w<=800);
    for(int y=0;y<h;y++){
        for(int x=0;x<w;x++){
            uint32_t v;memcpy(&v,data+(size_t)y*stride+4*x,4);
            rgb[3*x]=v>>16;rgb[3*x+1]=v>>8;rgb[3*x+2]=v;
        }
        CHECK(fwrite(rgb,3,(size_t)w,f)==(size_t)w);
    }''')
(d/"render-io.c").write_text(io)
g=Path("src/gfx/gfx-context.c").read_text()
g+=r'''
/* W07e experimental native-size bitmap path: same compositor, no polygon.
 * Restrict to integer pixel translation, opaque solid OVER, native size.
 * The caller falls back for everything else. Clip in target coordinates. */
int w07_bitmap_fill(gfx_t *g,const unsigned char rows[16],double x,double y)
{
    if(!usable(g)||g->gs->op!=GFX_OPERATOR_OVER)return 0;
    gfx_matrix_t *m=&g->gs->ctm,*dev=&g->gs->dev;
    if(m->xx!=1||m->yy!=1||m->xy!=0||m->yx!=0||
       dev->xx!=1||dev->yy!=1||dev->xy!=0||dev->yx!=0)return 0;
    double r,gr,b,a;
    if(!gfx_pattern_get_rgba(g->gs->source,&r,&gr,&b,&a)||a!=1)return 0;
    to_pixels(g,&x,&y);
    if(!isfinite(x)||!isfinite(y)||x< -1000000||x>1000000||y< -1000000||y>1000000||
       x!=floor(x)||y!=floor(y))return 0;
    int ix=(int)x,iy=(int)y,x0,y0,x1,y1;
    clip_box(g->gs,&x0,&y0,&x1,&y1);
    if(ix>=x1||ix+8<=x0||iy>=y1||iy+16<=y0)return 1;
    drawer d;
    if(drawer_init(&d,g,8)){
        for(int row=0;row<16;row++){
            int yy=iy+row;if(yy<y0||yy>=y1)continue;
            unsigned bits=rows[row];
            for(int col=0;col<8;){
                if(!(bits&(0x80u>>col))){col++;continue;}
                int start=col;while(col<8&&(bits&(0x80u>>col)))col++;
                int lo=ix+start,hi=ix+col;
                if(lo<x0)lo=x0;if(hi>x1)hi=x1;
                if(hi>lo)draw_span(&d,yy,lo,hi-lo,NULL);
            }
        }
    }
    drawer_free(&d);
    return 1;
}
'''
(d/"gfx-context.c").write_text(g)
b=Path("experiments/i486/bitmap-text.c").read_text()
b=replace(b,"static void line_path(gfx_t *g,Line *v,double x,double y,int fill){",'''extern int w07_bitmap_fill(gfx_t *,const unsigned char [16],double,double);
static int native_bitmap(gfx_t *g,const Run *r,unsigned c,double x,double y){
    if(r->font.em!=16*U||r->font.style!=NS_PANGO_STYLE_NORMAL||r->under||r->over||r->strike)return 0;
    int idx=c>=0x20&&c<=0x7e?(int)c-0x20:c>=0xa0&&c<=0xff?(int)c-0xa0+95:-1;
    if(idx<0)return 0;
    const unsigned char *rows=r->font.weight>=NS_PANGO_WEIGHT_BOLD?bitmap_bold[idx]:bitmap_normal[idx];
    return w07_bitmap_fill(g,rows,x,y);
}
static void line_path(gfx_t *g,Line *v,double x,double y,int fill){''')
b=replace(b,"            glyph_path(g,&r,c,gx,gy);","            int fast=fill&&native_bitmap(g,&r,c,gx,gy);\n            if(!fast)glyph_path(g,&r,c,gx,gy);")
b=replace(b,"if(fill){gfx_fill(g);if(r.fg)gfx_restore(g);}","if(fill){if(!fast)gfx_fill(g);if(r.fg)gfx_restore(g);}")
(d/"bitmap-text.c").write_text(b)
p=replace(r,"#define INPUT_MAX","extern void w07_phase(const char *);\n#define INPUT_MAX")
for old,new in [
("size_t len;char *source=read_html(input,&len);","w07_phase(\"start\");size_t len;char *source=read_html(input,&len);w07_phase(\"read\");"),
("CHECK(doc);\n    ns_css_set_viewport","CHECK(doc);w07_phase(\"parse\");\n    ns_css_set_viewport"),
("    ns_css_relayout_leave();","    ns_css_relayout_leave();w07_phase(\"cascade\");"),
("CHECK(root);\n    diagnostics","CHECK(root);w07_phase(\"layout\");\n    diagnostics"),
("CHECK(gfx_status(g)==GFX_STATUS_SUCCESS);\n    write_ppm","CHECK(gfx_status(g)==GFX_STATUS_SUCCESS);w07_phase(\"paint\");\n    write_ppm"),
("    write_ppm(surface,output,w,h);","    write_ppm(surface,output,w,h);w07_phase(\"serialize\");"),
("ns_css_stylesheet_cache_drop();free(source);","ns_css_stylesheet_cache_drop();free(source);w07_phase(\"cleanup\");")
]:p=replace(p,old,new)
(d/"render-profile.c").write_text(p)
