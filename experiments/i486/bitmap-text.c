/* SPDX-License-Identifier: GPL-3.0-or-later
 * W04a: experimental, single-threaded bitmap implementation of the
 * existing nstext public interface. Deliberately not a complete text engine.
 * Fixed-cell ASCII/Latin-1, LTR, UTF-8 byte offsets, one font per layout.
 * No dependency on the original font, shaping, or SDL implementation.
 */
#include "ns_pango.h"
#include "bitmap-glyphs.h"
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <math.h>
#include <limits.h>
#define U NS_PANGO_SCALE
#define MAX_TEXT 16384
#define MAX_LINES 4096
#define MAX_EM (128*U)
static void require(int ok,const char *why) { if(!ok){fprintf(stderr,"bitmap profile: %s\n",why);abort();} }
static void *alloc(size_t n) {void *p=calloc(1,n);require(p!=NULL,"allocation failed");return p;}
static int clamp(int n,int lo,int hi){return n<lo?lo:n>hi?hi:n;}
struct _PangoFontDescription { int em; NsPangoWeight weight; NsPangoStyle style; };
struct _PangoContext { int refs; NsPangoFontDescription font; NsPangoDirection dir; };
struct _PangoFontMetrics { int refs,em; };
typedef struct { NsPangoLayoutLine pub; int width; } Line;
struct _PangoLayout {
    int refs, len, width, dirty, nlines, capacity;
    NsPangoContext *context;
    NsPangoFontDescription font;
    char *text;
    Line *lines;
    NsPangoWrapMode wrap;
    NsPangoAlignment align;
};
struct _PangoLayoutIter { NsPangoLayout *layout; int line; };
static NsPangoFontDescription default_font(void) {
    return (NsPangoFontDescription){16*U,NS_PANGO_WEIGHT_NORMAL,NS_PANGO_STYLE_NORMAL};
}
NsPangoFontDescription *ns_pango_font_description_new(void){
    NsPangoFontDescription *d=alloc(sizeof *d); *d=default_font();return d;
}
NsPangoFontDescription *ns_pango_font_description_copy(const NsPangoFontDescription *d){
    NsPangoFontDescription *p=ns_pango_font_description_new();if(d)*p=*d;return p;
}
void ns_pango_font_description_free(NsPangoFontDescription *d){free(d);}
void ns_pango_font_description_set_family(NsPangoFontDescription *d,const char *f){(void)d;(void)f;/* one bundled monospace fallback */}
void ns_pango_font_description_set_family_static(NsPangoFontDescription *d,const char *f){ns_pango_font_description_set_family(d,f);}
void ns_pango_font_description_set_style(NsPangoFontDescription *d,NsPangoStyle s){d->style=s;}
void ns_pango_font_description_set_weight(NsPangoFontDescription *d,NsPangoWeight w){d->weight=w;}
void ns_pango_font_description_set_absolute_size(NsPangoFontDescription *d,double s){
    require(isfinite(s)&&s>=U&&s<=MAX_EM,"unsupported font size");d->em=(int)(s+0.5);
}
void ns_pango_font_description_set_size(NsPangoFontDescription *d,int s){
    ns_pango_font_description_set_absolute_size(d,s*(96.0/72.0));
}
NsPangoContext *ns_pango_gfx_create_context(gfx_t *g){
    (void)g;NsPangoContext *c=alloc(sizeof *c);c->refs=1;c->font=default_font();c->dir=NS_PANGO_DIRECTION_LTR;return c;
}
NsPangoContext *ns_pango_context_ref(NsPangoContext *c){++c->refs;return c;}
void ns_pango_context_unref(NsPangoContext *c){if(c&&!--c->refs)free(c);}
void ns_pango_gfx_update_context(gfx_t *g,NsPangoContext *c){(void)g;(void)c;}
void ns_pango_context_set_base_dir(NsPangoContext *c,NsPangoDirection d){
    require(d==NS_PANGO_DIRECTION_LTR||d==NS_PANGO_DIRECTION_WEAK_LTR||d==NS_PANGO_DIRECTION_NEUTRAL,"RTL/vertical layout not implemented");c->dir=d;
}
NsPangoDirection ns_pango_context_get_base_dir(NsPangoContext *c){return c->dir;}
NsPangoFontDescription *ns_pango_context_get_font_description(NsPangoContext *c){return &c->font;}
NsPangoFontMetrics *ns_pango_context_get_metrics(NsPangoContext *c,const NsPangoFontDescription *d,NsPangoLanguage *lang){
    (void)lang;NsPangoFontMetrics *m=alloc(sizeof *m);m->refs=1;m->em=d?d->em:c->font.em;return m;
}
int ns_pango_font_metrics_get_ascent(NsPangoFontMetrics *m){return m->em*3/4;}
int ns_pango_font_metrics_get_descent(NsPangoFontMetrics *m){return m->em-m->em*3/4;}
int ns_pango_font_metrics_get_height(NsPangoFontMetrics *m){return m->em;}
int ns_pango_font_metrics_get_approximate_char_width(NsPangoFontMetrics *m){return m->em/2;}
NsPangoFontMetrics *ns_pango_font_metrics_ref(NsPangoFontMetrics *m){++m->refs;return m;}
void ns_pango_font_metrics_unref(NsPangoFontMetrics *m){if(m&&!--m->refs)free(m);}
NsPangoLayout *ns_pango_layout_new(NsPangoContext *c){
    NsPangoLayout *l=alloc(sizeof *l);l->refs=1;l->context=ns_pango_context_ref(c);l->font=c->font;l->width=-1;l->dirty=1;l->wrap=NS_PANGO_WRAP_WORD;l->text=alloc(1);return l;
}
NsPangoLayout *ns_pango_gfx_create_layout(gfx_t *g){
    NsPangoContext *c=ns_pango_gfx_create_context(g);NsPangoLayout *l=ns_pango_layout_new(c);ns_pango_context_unref(c);return l;
}
NsPangoLayout *ns_pango_layout_ref(NsPangoLayout *l){++l->refs;return l;}
void ns_pango_layout_unref(NsPangoLayout *l){if(l&&!--l->refs){ns_pango_context_unref(l->context);free(l->text);free(l->lines);free(l);}}
NsPangoContext *ns_pango_layout_get_context(NsPangoLayout *l){return l->context;}
void ns_pango_layout_context_changed(NsPangoLayout *l){l->dirty=1;}
void ns_pango_layout_set_text(NsPangoLayout *l,const char *s,int n){
    require(s!=NULL,"null text");size_t count=n<0?strlen(s):(size_t)n;require(count<=MAX_TEXT,"text limit exceeded");
    char *p=alloc(count+1);memcpy(p,s,count);free(l->text);l->text=p;l->len=(int)count;l->dirty=1;
}
void ns_pango_layout_set_font_description(NsPangoLayout *l,const NsPangoFontDescription *d){l->font=d?*d:l->context->font;l->dirty=1;}
const NsPangoFontDescription *ns_pango_layout_get_font_description(NsPangoLayout *l){return &l->font;}
void ns_pango_layout_set_width(NsPangoLayout *l,int w){l->width=w;l->dirty=1;}
int ns_pango_layout_get_width(NsPangoLayout *l){return l->width;}
void ns_pango_layout_set_wrap(NsPangoLayout *l,NsPangoWrapMode w){l->wrap=w;l->dirty=1;}
void ns_pango_layout_set_alignment(NsPangoLayout *l,NsPangoAlignment a){l->align=a;}
NsPangoAlignment ns_pango_layout_get_alignment(NsPangoLayout *l){return l->align;}
/* Invalid UTF-8 consumes one byte and draws the missing-glyph box. */
static unsigned rune(const char *s,int end,int *p){
    int i=*p;unsigned c=(unsigned char)s[i++];*p=i;if(c<128)return c;
    int n=c>=0xc2&&c<=0xdf?1:c>=0xe0&&c<=0xef?2:c>=0xf0&&c<=0xf4?3:0;
    if(!n||i+n>end)return 0xfffd;
    unsigned v=c&((1u<<(6-n))-1);
    for(int k=0;k<n;k++){unsigned b=(unsigned char)s[i+k];if((b&0xc0)!=0x80)return 0xfffd;v=(v<<6)|(b&63);}
    if(v<(n==1?0x80u:n==2?0x800u:0x10000u)||v>0x10ffff||(v>=0xd800&&v<=0xdfff))return 0xfffd;
    *p=i+n;return v;
}
static int advance(NsPangoLayout *l,unsigned c,int x){
    int w=l->font.em/2;
    if(c=='\t'){int tab=w*8;return tab-x%tab;}
    return w;
}
static void add_line(NsPangoLayout *l,int a,int b,int width,int paragraph){
    require(l->nlines<MAX_LINES,"line limit exceeded");
    if(l->nlines==l->capacity){
        int cap=l->capacity?l->capacity*2:8;Line *p=realloc(l->lines,(size_t)cap*sizeof *p);require(p!=NULL,"line allocation failed");l->lines=p;l->capacity=cap;
    }
    Line *v=&l->lines[l->nlines++];*v=(Line){.pub={.layout=l,.start_index=a,.length=b-a,.is_paragraph_start=paragraph,.resolved_dir=NS_PANGO_DIRECTION_LTR},.width=width};
}
static void ensure(NsPangoLayout *l){
    if(!l->dirty)return;l->nlines=0;
    int start=0,paragraph=1;
    for(;;){
        int p=start,x=0,last=-1,lastx=0;
        while(p<l->len){
            int next=p;unsigned c=rune(l->text,l->len,&next);
            if(c=='\n'||c=='\r')break;
            int w=advance(l,c,x);
            require(x<=INT_MAX-w,"line width overflow");
            if(l->width>=0&&l->wrap!=NS_PANGO_WRAP_NONE&&x+w>l->width&&p>start){
                if(l->wrap!=NS_PANGO_WRAP_CHAR&&last>start){p=last;x=lastx;break;}
                if(l->wrap!=NS_PANGO_WRAP_WORD)break;
                /* Word mode preserves an overlong unbreakable word. */
            }
            x+=w;p=next;
            if(c==' '||c=='\t'||c=='-'){last=p;lastx=x;if(l->width>=0&&l->wrap==NS_PANGO_WRAP_WORD&&x>l->width)break;}
        }
        add_line(l,start,p,x,paragraph);
        if(p==l->len)break;
        if(l->text[p]=='\n'||l->text[p]=='\r'){
            char c=l->text[p++];if(c=='\r'&&p<l->len&&l->text[p]=='\n')p++;paragraph=1;
        }else{require(p>start,"no line progress");paragraph=0;}
        start=p;
    }
    l->dirty=0;
}
static Line *line_at(NsPangoLayout *l,int i){ensure(l);require(i>=0&&i<l->nlines,"invalid line");return &l->lines[i];}
static Line *as_line(NsPangoLayoutLine *p){return (Line *)p;}
static int align_x(NsPangoLayout *l,Line *v){
    int spare=l->width>v->width?l->width-v->width:0;
    return l->align==NS_PANGO_ALIGN_RIGHT?spare:l->align==NS_PANGO_ALIGN_CENTER?spare/2:0;
}
int ns_pango_layout_get_baseline(NsPangoLayout *l){return l->font.em*3/4;}
int ns_pango_layout_get_line_count(NsPangoLayout *l){ensure(l);return l->nlines;}
NsPangoLayoutLine *ns_pango_layout_get_line_readonly(NsPangoLayout *l,int i){ensure(l);return i<0||i>=l->nlines?NULL:&l->lines[i].pub;}
void ns_pango_layout_get_size(NsPangoLayout *l,int *w,int *h){
    ensure(l);int right=0;for(int i=0;i<l->nlines;i++){Line *v=&l->lines[i];int x=align_x(l,v)+v->width;if(x>right)right=x;}
    if(w)*w=right;if(h)*h=l->nlines*l->font.em;
}
void ns_pango_layout_get_pixel_size(NsPangoLayout *l,int *w,int *h){int a,b;ns_pango_layout_get_size(l,&a,&b);if(w)*w=NS_PANGO_PIXELS_CEIL(a);if(h)*h=NS_PANGO_PIXELS_CEIL(b);}
void ns_pango_layout_get_extents(NsPangoLayout *l,NsPangoRectangle *ink,NsPangoRectangle *logical){
    int w,h;ns_pango_layout_get_size(l,&w,&h);NsPangoRectangle r={0,0,w,h};if(ink)*ink=r;if(logical)*logical=r;
}
void ns_pango_layout_get_pixel_extents(NsPangoLayout *l,NsPangoRectangle *ink,NsPangoRectangle *logical){
    int w,h;ns_pango_layout_get_pixel_size(l,&w,&h);NsPangoRectangle r={0,0,w,h};if(ink)*ink=r;if(logical)*logical=r;
}
void ns_pango_layout_line_get_extents(NsPangoLayoutLine *p,NsPangoRectangle *ink,NsPangoRectangle *logical){
    Line *v=as_line(p);NsPangoRectangle r={0,-ns_pango_layout_get_baseline(p->layout),v->width,p->layout->font.em};if(ink)*ink=r;if(logical)*logical=r;
}
void ns_pango_layout_line_index_to_x(NsPangoLayoutLine *p,int index,int trailing,int *out){
    NsPangoLayout *l=p->layout;int i=p->start_index,end=i+p->length,x=0;index=clamp(index,i,end);
    while(i<end){int next=i;unsigned c=rune(l->text,end,&next);if(i>=index&&(!trailing||i>index))break;if(index>i&&index<next&&!trailing)break;x+=advance(l,c,x);i=next;}
    if(out)*out=x;
}
int ns_pango_layout_line_x_to_index(NsPangoLayoutLine *p,int target,int *index,int *trailing){
    NsPangoLayout *l=p->layout;int i=p->start_index,end=i+p->length,x=0;
    if(target<0){if(index)*index=i;if(trailing)*trailing=0;return 0;}
    while(i<end){int next=i;unsigned c=rune(l->text,end,&next);int w=advance(l,c,x);if(target<x+w){if(index)*index=i;if(trailing)*trailing=target-x>=w/2;return 1;}x+=w;i=next;}
    if(index)*index=end;if(trailing)*trailing=0;return target==x;
}
static int find_line(NsPangoLayout *l,int index){
    ensure(l);for(int i=0;i<l->nlines-1;i++)if(index<l->lines[i+1].pub.start_index)return i;return l->nlines-1;
}
void ns_pango_layout_index_to_line_x(NsPangoLayout *l,int index,int trailing,int *line,int *x){
    int i=find_line(l,index);if(line)*line=i;ns_pango_layout_line_index_to_x(&l->lines[i].pub,index,trailing,x);
}
void ns_pango_layout_index_to_pos(NsPangoLayout *l,int index,NsPangoRectangle *p){
    int i,x;ns_pango_layout_index_to_line_x(l,index,0,&i,&x);Line *v=&l->lines[i];
    int w=0,end=v->pub.start_index+v->pub.length;if(index>=v->pub.start_index&&index<end){int j=index;w=advance(l,rune(l->text,end,&j),x);}
    *p=(NsPangoRectangle){align_x(l,v)+x,i*l->font.em,w,l->font.em};
}
int ns_pango_layout_xy_to_index(NsPangoLayout *l,int x,int y,int *index,int *trailing){
    ensure(l);int i=clamp(y/l->font.em,0,l->nlines-1);Line *v=&l->lines[i];int inside=ns_pango_layout_line_x_to_index(&v->pub,x-align_x(l,v),index,trailing);return y>=0&&y<l->nlines*l->font.em&&inside;
}
NsPangoLayoutIter *ns_pango_layout_get_iter(NsPangoLayout *l){ensure(l);NsPangoLayoutIter *it=alloc(sizeof *it);it->layout=ns_pango_layout_ref(l);return it;}
void ns_pango_layout_iter_free(NsPangoLayoutIter *it){if(it){ns_pango_layout_unref(it->layout);free(it);}}
int ns_pango_layout_iter_next_line(NsPangoLayoutIter *it){if(it->line+1>=ns_pango_layout_get_line_count(it->layout))return 0;it->line++;return 1;}
NsPangoLayoutLine *ns_pango_layout_iter_get_line_readonly(NsPangoLayoutIter *it){return ns_pango_layout_get_line_readonly(it->layout,it->line);}
int ns_pango_layout_iter_get_baseline(NsPangoLayoutIter *it){return it->line*it->layout->font.em+ns_pango_layout_get_baseline(it->layout);}
void ns_pango_layout_iter_get_line_extents(NsPangoLayoutIter *it,NsPangoRectangle *ink,NsPangoRectangle *logical){
    NsPangoLayout *l=it->layout;Line *v=line_at(l,it->line);NsPangoRectangle r={align_x(l,v),it->line*l->font.em,v->width,l->font.em};if(ink)*ink=r;if(logical)*logical=r;
}
/* Append horizontal pixel runs as paths; at native size they are exact
 * 1px rectangles. The current gfx source, operator, CTM and clip apply. */
static void glyph_path(gfx_t *g,NsPangoLayout *l,unsigned c,double x,double y){
    if(c==' '||c=='\t'||c==0xa0)return;
    int idx=c>=0x20&&c<=0x7e?(int)c-0x20:c>=0xa0&&c<=0xff?(int)c-0xa0+95:-1;
    const unsigned char *rows=idx<0?NULL:(l->font.weight>=NS_PANGO_WEIGHT_BOLD?bitmap_bold[idx]:bitmap_normal[idx]);
    double scale=l->font.em/(16.0*U);
    for(int r=0;r<16;r++){
        unsigned bits=rows?rows[r]:(r==1||r==14?0x7e:r>1&&r<14?0x42:0);
        double slant=l->font.style==NS_PANGO_STYLE_NORMAL?0:(12-r)*scale/5;
        for(int col=0;col<8;){if(!(bits&(0x80u>>col))){col++;continue;}int a=col;while(col<8&&(bits&(0x80u>>col)))col++;gfx_rectangle(g,x+a*scale+slant,y+r*scale,(col-a)*scale,scale);}
    }
}
static void line_path(gfx_t *g,Line *v,double x,double y,int fill){
    NsPangoLayout *l=v->pub.layout;int p=v->pub.start_index,end=p+v->pub.length,offset=0;
    while(p<end){unsigned c=rune(l->text,end,&p);glyph_path(g,l,c,x+offset/(double)U,y);if(fill)gfx_fill(g);offset+=advance(l,c,offset);}
}
static void draw(gfx_t *g,NsPangoLayout *l,Line *only,int path_only){
    double x=0,y=0;if(gfx_has_current_point(g))gfx_get_current_point(g,&x,&y);ensure(l);
    gfx_path_t *old=NULL;if(!path_only){old=gfx_copy_path(g);gfx_new_path(g);}
    if(only)line_path(g,only,x,y-ns_pango_layout_get_baseline(l)/(double)U,!path_only);
    else for(int i=0;i<l->nlines;i++){Line *v=&l->lines[i];line_path(g,v,x+align_x(l,v)/(double)U,y+i*l->font.em/(double)U,!path_only);}
    if(!path_only){gfx_new_path(g);if(old){gfx_append_path(g,old);gfx_path_destroy(old);}}
}
void ns_pango_gfx_show_layout(gfx_t *g,NsPangoLayout *l){draw(g,l,NULL,0);}
void ns_pango_gfx_show_layout_line(gfx_t *g,NsPangoLayoutLine *p){draw(g,p->layout,as_line(p),0);}
void ns_pango_gfx_layout_path(gfx_t *g,NsPangoLayout *l){draw(g,l,NULL,1);}
const char *ns_pango_version_string(void){return "weststar-i486-bitmap-W04a";}
