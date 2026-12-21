"""M17: patch M13A2 native-strike adapter, leaving all metrics unchanged."""
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text()
def replace(a,b):
    global s
    assert s.count(a)==1,(a,s.count(a))
    s=s.replace(a,b,1)
replace('int width,asc,desc,top,gap_count,gap_extra,gap_start,gap_end; } Line;',
        'int width,asc,desc,top,gap_count,gap_extra,gap_start,gap_end; int ink_top,ink_bottom; } Line;')
# Compute conservative, baseline-relative vertical ink bounds while the
# original line metrics are already being measured. Do not use logical
# line rectangles alone: native PCF bearings, script rise, decorations,
# and integer rounding can all extend ink beyond them.
replace('''        Run r=run_at(l,i);rune(l->text,end,&i);
        int asc=r.shape?-r.rect.y:font_ascent(&r.font)+r.rise;
        int desc=r.shape?r.rect.y+r.rect.height:font_descent(&r.font)-r.rise;
        if(asc>v->asc)v->asc=asc;
        if(desc>v->desc)v->desc=desc;''','''        Run r=run_at(l,i);unsigned c=rune(l->text,end,&i);
        int asc=r.shape?-r.rect.y:font_ascent(&r.font)+r.rise;
        int desc=r.shape?r.rect.y+r.rect.height:font_descent(&r.font)-r.rise;
        if(asc>v->asc)v->asc=asc;
        if(desc>v->desc)v->desc=desc;
        if(!r.shape){
            int t=-asc,b=desc;
            if(r.font.family==FAMILY_MONO){
                /* The original mono path is a 16-row scaled cell. */
                b=t+r.font.em;
            }else{
                const T01Glyph *gl=&strike(&r.font)->glyph[glyph_index(c)];
                int scale=choice(&r.font).scale;
                int lo=gl->y*scale*U-r.rise-U;
                int hi=(gl->y+gl->h)*scale*U-r.rise+U;
                if(lo<t)t=lo;
                if(hi>b)b=hi;
            }
            /* All three original underline/overline/strike rectangles
             * lie within this generous range around the baseline. */
            if(r.under||r.over||r.strike){
                int lo=-r.rise-r.font.em-U,hi=-r.rise+r.font.em+U;
                if(lo<t)t=lo;
                if(hi>b)b=hi;
            }
            if(t<v->ink_top)v->ink_top=t;
            if(b>v->ink_bottom)v->ink_bottom=b;
        }''')
replace('extern int w07_bitmap_fill(gfx_t *,const unsigned char [16],double,double);',r'''extern int w07_bitmap_fill(gfx_t *,const unsigned char [16],double,double);
extern int m17_text_clip_y(gfx_t *,double *,double *);
extern int m17_bitmap_fill(gfx_t *,const uint8_t *,int,int,int,double,double);
typedef struct { unsigned blit,clipped,legacy,skipped_lines; } M17Stats;
static int m17_proportional(gfx_t *g,const Run *r,unsigned c,double x,double y){
    if(r->font.family==FAMILY_MONO || r->under || r->over || r->strike)return 0;
    /* Reproduce exactly the rounded coordinates in the old glyph_path. */
    if(c==' '||c=='\t'||c==0xa0||r->font.em<=0)
        return m17_bitmap_fill(g,NULL,0,0,1,0,0);
    const T01Strike *st=strike(&r->font);
    const T01Glyph *gl=&st->glyph[glyph_index(c)];
    int scale=choice(&r->font).scale;
    double baseline=floor(y+font_ascent(&r->font)/(double)U+0.5);
    x=floor(x+0.5);
    return m17_bitmap_fill(g,st->bits+gl->off,gl->w,gl->h,scale,
        x+gl->x*scale,baseline+gl->y*scale);
}
static int m17_line_visible(const Line *v,double y,double top,double bottom){
    /* Include the full per-character background rectangles and 1px
     * extra on both sides to avoid rounding at a band boundary. */
    double t=y+fmin(0.0,((double)v->asc+v->ink_top)/U)-1;
    double b=y+fmax(((double)v->asc+v->desc)/U,((double)v->asc+v->ink_bottom)/U)+1;
    return bottom>top && !(b<=top || t>=bottom);
}''')
replace('static void line_path(gfx_t *g,Line *v,double x,double y,int fill){',
        'static void line_path(gfx_t *g,Line *v,double x,double y,int fill,int optimize,M17Stats *stats){')
replace('''            int fast=fill&&native_bitmap(g,&r,c,gx,gy);
            if(!fast)glyph_path(g,&r,c,gx,gy);''','''            int fast=fill&&optimize?m17_proportional(g,&r,c,gx,gy):0;
            if(stats){if(fast==1)stats->blit++;else if(fast==2)stats->clipped++;else stats->legacy++;}
            if(!fast)fast=fill&&native_bitmap(g,&r,c,gx,gy);
            if(!fast)glyph_path(g,&r,c,gx,gy);''')
replace('''    if(only)line_path(g,only,x,y-only->asc/(double)U,!path_only);
    else for(int i=0;i<l->nlines;i++){Line *v=&l->lines[i];line_path(g,v,x+align_x(l,v)/(double)U,y+v->top/(double)U,!path_only);}''','''    int optimize=!path_only&&!getenv("M17_SLOW_TEXT");
    double clip0=0,clip1=0;
    int cull=optimize&&m17_text_clip_y(g,&clip0,&clip1);
    M17Stats counts={0},*stats=optimize&&getenv("M17_STATS")?&counts:NULL;
    if(only){
        double yy=y-only->asc/(double)U;
        if(!cull||m17_line_visible(only,yy,clip0,clip1))
            line_path(g,only,x,yy,!path_only,optimize,stats);
        else if(stats)stats->skipped_lines++;
    }else for(int i=0;i<l->nlines;i++){
        Line *v=&l->lines[i];double yy=y+v->top/(double)U;
        if(!cull||m17_line_visible(v,yy,clip0,clip1))
            line_path(g,v,x+align_x(l,v)/(double)U,yy,!path_only,optimize,stats);
        else if(stats)stats->skipped_lines++;
    }
    if(stats)fprintf(stderr,"M17 TEXT blit=%u clipped=%u legacy=%u skipped_lines=%u\\n",
        counts.blit,counts.clipped,counts.legacy,counts.skipped_lines);''')
Path(sys.argv[2]).write_text(s)
