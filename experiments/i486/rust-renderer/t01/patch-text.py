#!/usr/bin/env python3
"""Create a candidate from the proven W07e text adapter; no upstream changes."""
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text()
def replace(a,b):
 global s
 assert s.count(a)==1, (a,s.count(a))
 s=s.replace(a,b)
replace('#include "bitmap-glyphs.h"','#include "bitmap-glyphs.h"\n#include "atlas.h"\n#include <strings.h>')
replace('struct _PangoFontDescription { int em; NsPangoWeight weight; NsPangoStyle style; };','''enum { FAMILY_MONO, FAMILY_SANS, FAMILY_SERIF };
struct _PangoFontDescription { int em; NsPangoWeight weight; NsPangoStyle style; int family; };
static int font_family(const char *s){
    if(!s)return FAMILY_SANS;
    /* CSS resolver normally hands us one known family. Also accept lists. */
    char name[96];while(*s){
        while(*s==' '||*s=='\\t'||*s=='"'||*s=='\\''||*s==',')s++;
        const char *end=s;while(*end&&*end!=',')end++;
        size_t n=end-s;while(n&&(s[n-1]==' '||s[n-1]=='"'||s[n-1]=='\\''))n--;
        if(n&&n<sizeof name){
            memcpy(name,s,n);name[n]=0;
            if(!strcasecmp(name,"monospace")||!strcasecmp(name,"Courier")||!strcasecmp(name,"Courier New")||!strcasecmp(name,"Liberation Mono")||!strcasecmp(name,"Terminus"))return FAMILY_MONO;
            if(!strcasecmp(name,"serif")||!strcasecmp(name,"Times")||!strcasecmp(name,"Times New Roman")||!strcasecmp(name,"Liberation Serif")||!strcasecmp(name,"Georgia"))return FAMILY_SERIF;
            if(!strcasecmp(name,"sans-serif")||!strcasecmp(name,"sans")||!strcasecmp(name,"Arial")||!strcasecmp(name,"Helvetica")||!strcasecmp(name,"Liberation Sans")||!strcasecmp(name,"Verdana")||!strcasecmp(name,"Tahoma")||!strcasecmp(name,"system-ui"))return FAMILY_SANS;
        }
        s=end;if(*s)s++;
    }return FAMILY_SANS;
}
static int safe_size(double s){return !isfinite(s)?16*U:s<=0?0:s>=MAX_EM?MAX_EM:(int)(s+0.5);}
static const T01Strike *strike(const NsPangoFontDescription *d){
    int f=d->family==FAMILY_SERIF?4:0;
    if(d->weight>=NS_PANGO_WEIGHT_BOLD)f+=2;
    if(d->em>=14*U)f++;
    return &t01_strikes[f];
}
static unsigned glyph_index(unsigned c){
    if(c>=32&&c<=126)return c-32;
    if(c>=160&&c<=255)return c-160+95;
    for(unsigned i=0;i<sizeof t01_extra/sizeof t01_extra[0];i++)if(c==t01_extra[i])return 191+i;
    return 191+sizeof t01_extra/sizeof t01_extra[0]-1;
}
static int scale_metric(const NsPangoFontDescription *d,int v){
    return (int)((int64_t)d->em*v/strike(d)->size);
}
static int font_ascent(const NsPangoFontDescription *d){return d->family==FAMILY_MONO?d->em*3/4:scale_metric(d,strike(d)->asc);}
static int font_descent(const NsPangoFontDescription *d){return d->family==FAMILY_MONO?d->em-d->em*3/4:scale_metric(d,strike(d)->desc);}
static int font_advance(const NsPangoFontDescription *d,unsigned c){
    if(d->family==FAMILY_MONO)return d->em/2;
    const T01Strike *st=strike(d);
    return (int)((int64_t)d->em*st->glyph[glyph_index(c)].adv/(64*st->size));
}''')
replace('struct _PangoFontMetrics { int refs,em; };','struct _PangoFontMetrics { int refs,asc,desc,width; };')
replace('A_NOP, A_SIZE,','A_NOP, A_FAMILY, A_SIZE,')
replace('int width,asc,desc,top; } Line;','int width,asc,desc,top,gap_count,gap_extra,gap_end; } Line;')
replace('    int indent;','    int indent,justify;')
replace('(NsPangoFontDescription){16*U,NS_PANGO_WEIGHT_NORMAL,NS_PANGO_STYLE_NORMAL}', '(NsPangoFontDescription){16*U,NS_PANGO_WEIGHT_NORMAL,NS_PANGO_STYLE_NORMAL,FAMILY_MONO}')
replace('void ns_pango_font_description_set_family(NsPangoFontDescription *d,const char *f){(void)d;(void)f;/* one bundled monospace fallback */}','void ns_pango_font_description_set_family(NsPangoFontDescription *d,const char *f){d->family=font_family(f);}')
replace('require(isfinite(s)&&s>=U&&s<=MAX_EM,"unsupported font size");d->em=(int)(s+0.5);','d->em=safe_size(s);')
replace('if(str){const char *p=str+strlen(str);','if(str){d->family=font_family(str);const char *p=str+strlen(str);')
replace('(void)lang;NsPangoFontMetrics *m=alloc(sizeof *m);m->refs=1;m->em=d?d->em:c->font.em;return m;','(void)lang;NsPangoFontMetrics *m=alloc(sizeof *m);m->refs=1;if(!d)d=&c->font;m->asc=font_ascent(d);m->desc=font_descent(d);m->width=font_advance(d,\'0\');return m;')
replace('return m->em*3/4;','return m->asc;')
replace('return m->em-m->em*3/4;','return m->desc;')
replace('return m->em;}','return m->asc+m->desc;}')
replace('return m->em/2;','return m->width;')
replace('require(v>=U&&v<=MAX_EM,"range font size");return &new_attr(A_SIZE,v)->pub;','return &new_attr(A_SIZE,safe_size(v))->pub;')
replace('NsPangoAttribute *ns_pango_attr_family_new(const char *v){(void)v;return &new_attr(A_NOP,0)->pub;}','NsPangoAttribute *ns_pango_attr_family_new(const char *v){return &new_attr(A_FAMILY,font_family(v))->pub;}')
replace('static NsPangoFontMap map={1};static NsPangoFontFamily family={"monospace"};','static NsPangoFontMap map={1};static NsPangoFontFamily families[]={{"monospace"},{"sans-serif"},{"serif"},{"Arial"},{"Helvetica"},{"Times"},{"Times New Roman"},{"Courier"},{"Courier New"},{"Liberation Sans"},{"Liberation Serif"},{"Liberation Mono"},{"Georgia"},{"Verdana"},{"Tahoma"},{"system-ui"},{"Terminus"}};')
replace('(void)m;*out=alloc(sizeof **out);(*out)[0]=&family;*n=1;','(void)m;*n=sizeof families/sizeof families[0];*out=alloc(*n*sizeof **out);for(int i=0;i<*n;i++)(*out)[i]=&families[i];')
replace('(void)l;require(h==-1,"height limit/line clamp unsupported");','(void)l;(void)h;/* graceful unlimited-height fallback */')
replace('(void)l;require(m==NS_PANGO_ELLIPSIZE_NONE,"ellipsizing unsupported");','(void)l;(void)m;/* graceful no-ellipsis fallback */')
replace('(void)l;require(!v,"justification unsupported");','l->justify=!!v;l->dirty=1;')
replace('(void)l;return 0;}\nvoid ns_pango_layout_set_auto_dir','return l->justify;}\nvoid ns_pango_layout_set_auto_dir')
replace('case A_SIZE:r.font.em=a->value;','case A_FAMILY:r.font.family=a->value;break;case A_SIZE:r.font.em=a->value;')
replace('int w=r.font.em/2;','int w=font_advance(&r.font,c);')
replace('int tab=w*8;return tab-x%tab;','int tab=font_advance(&r.font,\' \')*8;return tab>0?tab-x%tab:0;')
replace('v->asc=l->font.em*3/4;v->desc=l->font.em-v->asc;','v->asc=font_ascent(&l->font);v->desc=font_descent(&l->font);')
replace('r.font.em*3/4+r.rise','font_ascent(&r.font)+r.rise')
replace('r.font.em-r.font.em*3/4-r.rise','font_descent(&r.font)-r.rise')
replace('static void measure_line(NsPangoLayout *l,Line *v){','''static int line_advance(NsPangoLayout *l,Line *v,unsigned c,int x,int p,int *gap){
    int w=advance(l,c,x,p);
    if(c==' '&&p<v->gap_end&&v->gap_count){
        int i=(*gap)++;
        w+=v->gap_extra/v->gap_count+(i<v->gap_extra%v->gap_count);
    }return w;
}
static void justify_line(NsPangoLayout *l,Line *v){
    if(!l->justify||l->width<0||l->wrap==NS_PANGO_WRAP_NONE)return;
    int p=v->pub.start_index,end=p+v->pub.length;
    /* Exclude trailing spaces and the final line of each paragraph. */
    while(end>p&&(l->text[end-1]==' '||l->text[end-1]=='\\t'))end--;
    while(p<end&&l->text[p]==' ')p++;
    for(;p<end;p++){if(l->text[p]=='\\t'){v->gap_count=0;return;}if(l->text[p]==' ')v->gap_count++;}
    int avail=l->width-(v->pub.is_paragraph_start&&l->indent>0?l->indent:0);
    if(v->gap_count&&v->width<avail){v->gap_end=end;v->gap_extra=avail-v->width;v->width=avail;}
    else v->gap_count=0;
}
static void measure_line(NsPangoLayout *l,Line *v){''')
replace('add_line(l,start,p,x,paragraph);','add_line(l,start,p,x,paragraph);\n        if(p<l->len&&l->text[p]!=\'\\n\'&&l->text[p]!=\'\\r\')justify_line(l,&l->lines[l->nlines-1]);')
# Leading spaces must not count toward justification; store beginning too.
replace('gap_count,gap_extra,gap_end','gap_count,gap_extra,gap_start,gap_end')
replace("c==' '&&p<v->gap_end&&v->gap_count","c==' '&&p>=v->gap_start&&p<v->gap_end&&v->gap_count")
replace("while(p<end&&l->text[p]==' ')p++;\n    for", "while(p<end&&l->text[p]==' ')p++;\n    v->gap_start=p;\n    for")
replace('int i=p->start_index,end=i+p->length,x=0;index=clamp(index,i,end);','int i=p->start_index,end=i+p->length,x=0,gap=0;index=clamp(index,i,end);')
replace('x+=advance(l,c,x,i);i=next;','x+=line_advance(l,as_line(p),c,x,i,&gap);i=next;')
replace('int i=p->start_index,end=i+p->length,x=0;\n    if(target<0)','int i=p->start_index,end=i+p->length,x=0,gap=0;\n    if(target<0)')
replace('int w=advance(l,c,x,i);if(target<x+w)','int w=line_advance(l,as_line(p),c,x,i,&gap);if(target<x+w)')
replace('int j=index;w=advance(l,rune(l->text,end,&j),x,index);','int j=index;unsigned c=rune(l->text,end,&j);w=advance(l,c,x,index);if(c==\' \'&&v->gap_count&&index>=v->gap_start&&index<v->gap_end){int g=0;for(int k=v->gap_start;k<index;k++)if(l->text[k]==\' \')g++;w+=v->gap_extra/v->gap_count+(g<v->gap_extra%v->gap_count);}')
# Preserve monochrome native-size fast path for the existing mono face.
replace('if(r->font.em!=16*U||','if(r->font.family!=FAMILY_MONO||r->font.em!=16*U||')
replace("if(c==' '||c=='\\t'||c==0xa0)return;\n    int idx=",'''if(c==' '||c=='\\t'||c==0xa0||run->font.em<=0)return;
    if(run->font.family!=FAMILY_MONO){
        const T01Strike *st=strike(&run->font);
        const T01Glyph *gl=&st->glyph[glyph_index(c)];
        double scale=run->font.em/(double)(st->size*U);
        double baseline=y+font_ascent(&run->font)/(double)U;
        const uint8_t *bits=st->bits+gl->off;int stride=(gl->w+7)/8;
        for(int r=0;r<gl->h;r++){
            double slant=run->font.style==NS_PANGO_STYLE_NORMAL?0:-(gl->y+r)*scale/5;
            for(int col=0;col<gl->w;){
                if(!(bits[r*stride+col/8]&(128>>(col%8)))){col++;continue;}
                int a=col;while(col<gl->w&&(bits[r*stride+col/8]&(128>>(col%8))))col++;
                gfx_rectangle(g,x+(gl->x+a)*scale+slant,baseline+(gl->y+r)*scale,(col-a)*scale,scale);
            }
        }return;
    }
    int idx=''')
replace('end=p+v->pub.length,offset=0;','end=p+v->pub.length,offset=0,gap=0;')
replace('int w=advance(l,c,offset,start);','int w=line_advance(l,v,c,offset,start,&gap);')
replace('v->asc-r.font.em*3/4-r.rise','v->asc-font_ascent(&r.font)-r.rise')
replace('if(r.under)gfx_rectangle(g,gx,gy+r.font.em*0.8125/U,w/(double)U,1);','if(r.under)gfx_rectangle(g,gx,gy+font_ascent(&r.font)/(double)U+r.font.em*0.0625/U,w/(double)U,1);')
replace('if(r.strike)gfx_rectangle(g,gx,gy+r.font.em*0.45/U,w/(double)U,1);','if(r.strike)gfx_rectangle(g,gx,gy+font_ascent(&r.font)/(double)U-r.font.em*0.30/U,w/(double)U,1);')
# Actual ink extents for proportional glyphs, giving CSS ex/cap units real metrics.
replace('void ns_pango_layout_get_extents(NsPangoLayout *l,NsPangoRectangle *ink,NsPangoRectangle *logical){\n    int w,h;ns_pango_layout_get_size(l,&w,&h);NsPangoRectangle r={0,0,w,h};if(ink)*ink=r;if(logical)*logical=r;\n}', '''static NsPangoRectangle line_ink(Line *v){
    NsPangoLayout *l=v->pub.layout;int p=v->pub.start_index,end=p+v->pub.length,x=0,gap=0,seen=0,x0=0,x1=0,y0=0,y1=0;
    while(p<end){
        int at=p;unsigned c=rune(l->text,end,&p);Run r=run_at(l,at);
        int w=line_advance(l,v,c,x,at,&gap);
        if(c!=' '&&c!='\\t'&&c!=0xa0&&r.font.em>0){
            int a=x,b=x+w,t=-font_ascent(&r.font)-r.rise,bot=font_descent(&r.font)-r.rise;
            if(r.shape){a=x+r.rect.x;b=a+r.rect.width;t=r.rect.y;bot=t+r.rect.height;}
            else if(r.font.family!=FAMILY_MONO){
                const T01Glyph *g=&strike(&r.font)->glyph[glyph_index(c)];
                a=x+scale_metric(&r.font,g->x);b=a+scale_metric(&r.font,g->w);
                t=scale_metric(&r.font,g->y)-r.rise;bot=t+scale_metric(&r.font,g->h);
            }
            if(!seen||a<x0)x0=a;if(!seen||b>x1)x1=b;if(!seen||t<y0)y0=t;if(!seen||bot>y1)y1=bot;seen=1;
        }x+=w;
    }return (NsPangoRectangle){x0,y0,x1-x0,y1-y0};
}
void ns_pango_layout_get_extents(NsPangoLayout *l,NsPangoRectangle *ink,NsPangoRectangle *logical){
    int w,h;ns_pango_layout_get_size(l,&w,&h);if(logical)*logical=(NsPangoRectangle){0,0,w,h};
    if(ink){int seen=0,x0=0,x1=0,y0=0,y1=0;for(int i=0;i<l->nlines;i++){
        Line *v=&l->lines[i];NsPangoRectangle r=line_ink(v);if(!r.width&&!r.height)continue;
        r.x+=align_x(l,v);r.y+=v->top+v->asc;
        if(!seen||r.x<x0)x0=r.x;if(!seen||r.x+r.width>x1)x1=r.x+r.width;if(!seen||r.y<y0)y0=r.y;if(!seen||r.y+r.height>y1)y1=r.y+r.height;seen=1;
    }*ink=(NsPangoRectangle){x0,y0,x1-x0,y1-y0};}
}''')
replace('int w,h;ns_pango_layout_get_pixel_size(l,&w,&h);NsPangoRectangle r={0,0,w,h};if(ink)*ink=r;if(logical)*logical=r;','NsPangoRectangle a,b;ns_pango_layout_get_extents(l,ink?&a:NULL,logical?&b:NULL);if(ink){int x=NS_PANGO_PIXELS_FLOOR(a.x),y=NS_PANGO_PIXELS_FLOOR(a.y);*ink=(NsPangoRectangle){x,y,NS_PANGO_PIXELS_CEIL(a.x+a.width)-x,NS_PANGO_PIXELS_CEIL(a.y+a.height)-y};}if(logical)*logical=(NsPangoRectangle){0,0,NS_PANGO_PIXELS_CEIL(b.width),NS_PANGO_PIXELS_CEIL(b.height)};')
replace('NsPangoRectangle r={0,-v->asc,v->width,v->asc+v->desc};if(ink)*ink=r;if(logical)*logical=r;','NsPangoRectangle r={0,-v->asc,v->width,v->asc+v->desc};if(ink)*ink=line_ink(v);if(logical)*logical=r;')
replace('NsPangoRectangle r={align_x(l,v),v->top,v->width,v->asc+v->desc};if(ink)*ink=r;if(logical)*logical=r;','NsPangoRectangle r={align_x(l,v),v->top,v->width,v->asc+v->desc};if(ink){*ink=line_ink(v);ink->x+=r.x;ink->y+=v->top+v->asc;}if(logical)*logical=r;')
replace('"weststar-i486-bitmap-W04b"','"weststar-i486-proportional-T01"')
Path(sys.argv[2]).write_text(s)
