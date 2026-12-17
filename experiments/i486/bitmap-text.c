/* SPDX-License-Identifier: GPL-3.0-or-later
 * W04b: experimental, single-threaded bitmap implementation of the
 * existing nstext public interface. Deliberately not a complete text engine.
 * Fixed-cell ASCII/Latin-1, LTR, UTF-8 byte offsets, bounded range attributes.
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
enum AttrKind { A_NOP, A_SIZE, A_WEIGHT, A_STYLE, A_DESC, A_LETTER, A_WORD, A_RISE, A_SHAPE, A_BREAK, A_FG, A_BG, A_FGA, A_BGA, A_UNDER, A_OVER, A_STRIKE };
typedef struct { NsPangoAttribute pub; int value; NsPangoFontDescription font; NsPangoRectangle rect; uint16_t rgb[3]; } Attr;
struct _PangoAttrList { int refs,count,cap; Attr **v; };
struct _PangoTabArray { int n,pixels; int *stops; };
struct _PangoLanguage { const char *name; };
struct _PangoFontMap { int serial; };
struct _PangoFontFamily { const char *name; };
typedef struct { NsPangoLayoutLine pub; int width,asc,desc,top; } Line;
typedef struct { NsPangoFontDescription font; int letter,word,rise,shape,allow; NsPangoRectangle rect; int fg,bg; uint16_t rgb[3],bg_rgb[3],alpha,bg_alpha; int under,over,strike; } Run;
struct _PangoLayout {
    int refs, len, width, dirty, nlines, capacity;
    NsPangoContext *context;
    NsPangoFontDescription font;
    char *text;
    Line *lines;
    NsPangoWrapMode wrap;
    NsPangoAlignment align;
    NsPangoAttrList *attrs;
    NsPangoTabArray *tabs;
    int indent;
    float spacing;
    NsPangoLogAttr *logs;
    int nlogs;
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
void ns_pango_font_description_set_stretch(NsPangoFontDescription *d,NsPangoStretch v){(void)d;(void)v;/* fixed-cell font has one stretch */}
void ns_pango_font_description_set_variant(NsPangoFontDescription *d,NsPangoVariant v){(void)d;(void)v;/* no alternate glyphs */}
void ns_pango_font_description_set_variations(NsPangoFontDescription *d,const char *v){(void)d;(void)v;/* no variable font axes */}
NsPangoFontDescription *ns_pango_font_description_from_string(const char *str){
    NsPangoFontDescription *d=ns_pango_font_description_new();
    if(str){const char *p=str+strlen(str);while(p>str&&p[-1]!=' ')p--;char *end;double n=strtod(p,&end);
    if(end!=p&&!*end&&n>0&&n<=96)ns_pango_font_description_set_absolute_size(d,n*U*96/72);
    if(strstr(str,"Bold"))d->weight=NS_PANGO_WEIGHT_BOLD;
    if(strstr(str,"Italic"))d->style=NS_PANGO_STYLE_ITALIC;}
    return d;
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
static Attr *new_attr(int kind,int value){Attr *a=alloc(sizeof *a);a->pub.type=kind;a->pub.end_index=UINT_MAX;a->value=value;return a;}
#define ATTR_INT(name,kind,type) NsPangoAttribute *ns_pango_attr_##name##_new(type v){return &new_attr(kind,(int)v)->pub;}
NsPangoAttribute *ns_pango_attr_size_new_absolute(int v){require(v>=U&&v<=MAX_EM,"range font size");return &new_attr(A_SIZE,v)->pub;}
ATTR_INT(weight,A_WEIGHT,NsPangoWeight)
ATTR_INT(style,A_STYLE,NsPangoStyle)
ATTR_INT(stretch,A_NOP,NsPangoStretch)
ATTR_INT(variant,A_NOP,NsPangoVariant)
ATTR_INT(rise,A_RISE,int)
ATTR_INT(letter_spacing,A_LETTER,int)
ATTR_INT(word_spacing,A_WORD,int)
ATTR_INT(allow_breaks,A_BREAK,int)
ATTR_INT(insert_hyphens,A_NOP,int)
ATTR_INT(underline,A_UNDER,NsPangoUnderline)
ATTR_INT(overline,A_OVER,NsPangoOverline)
ATTR_INT(strikethrough,A_STRIKE,int)
ATTR_INT(foreground_alpha,A_FGA,uint16_t)
ATTR_INT(background_alpha,A_BGA,uint16_t)
#undef ATTR_INT
NsPangoAttribute *ns_pango_attr_family_new(const char *v){(void)v;return &new_attr(A_NOP,0)->pub;}
NsPangoAttribute *ns_pango_attr_font_features_new(const char *v){(void)v;return &new_attr(A_NOP,0)->pub;}
NsPangoAttribute *ns_pango_attr_language_new(NsPangoLanguage *v){(void)v;return &new_attr(A_NOP,0)->pub;}
NsPangoAttribute *ns_pango_attr_font_desc_new(const NsPangoFontDescription *v){Attr *a=new_attr(A_DESC,0);a->font=*v;return &a->pub;}
NsPangoAttribute *ns_pango_attr_shape_new(const NsPangoRectangle *ink,const NsPangoRectangle *logical){(void)ink;Attr *a=new_attr(A_SHAPE,0);a->rect=*logical;require(logical->width>=0&&logical->width<=MAX_EM*16&&logical->height>=0&&logical->height<=MAX_EM*16&&logical->y>=-MAX_EM*16&&logical->y<=MAX_EM*16,"shape range");return &a->pub;}
static NsPangoAttribute *color_attr(int k,uint16_t r,uint16_t g,uint16_t b){Attr *a=new_attr(k,0);a->rgb[0]=r;a->rgb[1]=g;a->rgb[2]=b;return &a->pub;}
#define ATTR_COLOR(name,kind) NsPangoAttribute *ns_pango_attr_##name##_new(uint16_t r,uint16_t g,uint16_t b){return color_attr(kind,r,g,b);}
ATTR_COLOR(foreground,A_FG)
ATTR_COLOR(background,A_BG)
ATTR_COLOR(underline_color,A_NOP)
ATTR_COLOR(overline_color,A_NOP)
ATTR_COLOR(strikethrough_color,A_NOP)
#undef ATTR_COLOR
void ns_pango_attribute_destroy(NsPangoAttribute *a){free(a);}
NsPangoAttrList *ns_pango_attr_list_new(void){NsPangoAttrList *a=alloc(sizeof *a);a->refs=1;return a;}
NsPangoAttrList *ns_pango_attr_list_ref(NsPangoAttrList *a){if(a)++a->refs;return a;}
void ns_pango_attr_list_unref(NsPangoAttrList *a){if(a&&!--a->refs){for(int i=0;i<a->count;i++)free(a->v[i]);free(a->v);free(a);}}
void ns_pango_attr_list_insert(NsPangoAttrList *a,NsPangoAttribute *v){
    require(a&&v&&a->count<4096,"attribute limit");
    if(a->count==a->cap){int c=a->cap?a->cap*2:8;Attr **p=realloc(a->v,(size_t)c*sizeof *p);require(p!=NULL,"attribute allocation");a->v=p;a->cap=c;}
    a->v[a->count++]=(Attr *)v;
}
NsPangoTabArray *ns_pango_tab_array_new(int n,int pixels){require(n>0&&n<=128,"tab count");NsPangoTabArray *t=alloc(sizeof *t);t->n=n;t->pixels=pixels;t->stops=alloc((size_t)n*sizeof(int));return t;}
void ns_pango_tab_array_free(NsPangoTabArray *t){if(t){free(t->stops);free(t);}}
void ns_pango_tab_array_set_tab(NsPangoTabArray *t,int i,NsPangoTabAlign a,int loc){require(i>=0&&i<t->n&&a==NS_PANGO_TAB_LEFT&&loc>=0&&loc<=(t->pixels?INT_MAX/U:INT_MAX),"unsupported tab");t->stops[i]=t->pixels?loc*U:loc;}
static NsPangoLanguage lang={"en"};
NsPangoLanguage *ns_pango_language_from_string(const char *v){(void)v;return &lang;}
NsPangoLanguage *ns_pango_language_get_default(void){return &lang;}
const char *ns_pango_language_to_string(NsPangoLanguage *v){return v?v->name:"en";}
static NsPangoFontMap map={1};static NsPangoFontFamily family={"monospace"};
NsPangoFontMap *ns_pango_gfx_font_map_get_default(void){return &map;}
unsigned int ns_pango_font_map_get_serial(NsPangoFontMap *m){return m?(unsigned)m->serial:0;}
void ns_pango_font_map_list_families(NsPangoFontMap *m,NsPangoFontFamily ***out,int *n){(void)m;*out=alloc(sizeof **out);(*out)[0]=&family;*n=1;}
const char *ns_pango_font_family_get_name(NsPangoFontFamily *f){return f->name;}
void ns_pango_fc_font_map_config_changed(NsPangoFcFontMap *m){if(m)++m->serial;}
NsPangoLayout *ns_pango_layout_new(NsPangoContext *c){
    NsPangoLayout *l=alloc(sizeof *l);l->refs=1;l->context=ns_pango_context_ref(c);l->font=c->font;l->width=-1;l->dirty=1;l->wrap=NS_PANGO_WRAP_WORD;l->text=alloc(1);return l;
}
NsPangoLayout *ns_pango_gfx_create_layout(gfx_t *g){
    NsPangoContext *c=ns_pango_gfx_create_context(g);NsPangoLayout *l=ns_pango_layout_new(c);ns_pango_context_unref(c);return l;
}
NsPangoLayout *ns_pango_layout_ref(NsPangoLayout *l){++l->refs;return l;}
void ns_pango_layout_unref(NsPangoLayout *l){if(l&&!--l->refs){ns_pango_context_unref(l->context);free(l->text);free(l->lines);free(l->logs);ns_pango_attr_list_unref(l->attrs);ns_pango_tab_array_free(l->tabs);free(l);}}
NsPangoContext *ns_pango_layout_get_context(NsPangoLayout *l){return l->context;}
void ns_pango_layout_context_changed(NsPangoLayout *l){l->dirty=1;}
void ns_pango_layout_set_text(NsPangoLayout *l,const char *s,int n){
    require(s!=NULL,"null text");size_t count=n<0?strlen(s):(size_t)n;require(count<=MAX_TEXT,"text limit exceeded");
    char *p=alloc(count+1);memcpy(p,s,count);free(l->text);l->text=p;l->len=(int)count;l->dirty=1;
}
void ns_pango_layout_set_font_description(NsPangoLayout *l,const NsPangoFontDescription *d){l->font=d?*d:l->context->font;l->dirty=1;}
const NsPangoFontDescription *ns_pango_layout_get_font_description(NsPangoLayout *l){return &l->font;}
void ns_pango_layout_set_attributes(NsPangoLayout *l,NsPangoAttrList *a){ns_pango_attr_list_ref(a);ns_pango_attr_list_unref(l->attrs);l->attrs=a;l->dirty=1;}
void ns_pango_layout_set_tabs(NsPangoLayout *l,NsPangoTabArray *t){
    ns_pango_tab_array_free(l->tabs);l->tabs=NULL;
    if(t){l->tabs=ns_pango_tab_array_new(t->n,0);memcpy(l->tabs->stops,t->stops,(size_t)t->n*sizeof(int));}l->dirty=1;
}
void ns_pango_layout_set_line_spacing(NsPangoLayout *l,float f){require(isfinite(f)&&f>=0&&f<=8,"line spacing");l->spacing=f;l->dirty=1;}
void ns_pango_layout_set_indent(NsPangoLayout *l,int v){require(v>=-MAX_EM*16&&v<=MAX_EM*16,"indent");l->indent=v;l->dirty=1;}
void ns_pango_layout_set_height(NsPangoLayout *l,int h){(void)l;require(h==-1,"height limit/line clamp unsupported");}
void ns_pango_layout_set_ellipsize(NsPangoLayout *l,NsPangoEllipsizeMode m){(void)l;require(m==NS_PANGO_ELLIPSIZE_NONE,"ellipsizing unsupported");}
void ns_pango_layout_set_justify(NsPangoLayout *l,int v){(void)l;require(!v,"justification unsupported");}
int ns_pango_layout_get_justify(NsPangoLayout *l){(void)l;return 0;}
void ns_pango_layout_set_auto_dir(NsPangoLayout *l,int v){(void)l;(void)v;/* LTR only */}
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
static Run run_at(NsPangoLayout *l,int i){
    Run r={.font=l->font,.allow=1,.alpha=65535,.bg_alpha=65535};
    for(int k=0;l->attrs&&k<l->attrs->count;k++){Attr *a=l->attrs->v[k];if((unsigned)i<a->pub.start_index||(unsigned)i>=a->pub.end_index)continue;
        switch(a->pub.type){
        case A_SIZE:r.font.em=a->value;break;case A_WEIGHT:r.font.weight=a->value;break;case A_STYLE:r.font.style=a->value;break;case A_DESC:r.font=a->font;break;
        case A_LETTER:r.letter=a->value;break;case A_WORD:r.word=a->value;break;case A_RISE:r.rise=a->value;break;case A_SHAPE:r.shape=1;r.rect=a->rect;break;case A_BREAK:r.allow=a->value;break;
        case A_FG:r.fg=1;memcpy(r.rgb,a->rgb,sizeof r.rgb);break;case A_BG:r.bg=1;memcpy(r.bg_rgb,a->rgb,sizeof r.bg_rgb);break;
        case A_FGA:r.alpha=a->value;break;case A_BGA:r.bg_alpha=a->value;break;case A_UNDER:r.under=a->value;break;case A_OVER:r.over=a->value;break;case A_STRIKE:r.strike=a->value;break;
        default:break;
        }
    }
    require(r.letter>=-MAX_EM&&r.letter<=MAX_EM&&r.word>=-MAX_EM&&r.word<=MAX_EM&&r.rise>=-MAX_EM*16&&r.rise<=MAX_EM*16,"attribute bounds");
    return r;
}
static int advance(NsPangoLayout *l,unsigned c,int x,int i){
    Run r=run_at(l,i);if(r.shape)return r.rect.width;
    int w=r.font.em/2;
    if(c=='\t'){
        if(l->tabs)for(int k=0;k<l->tabs->n;k++)if(l->tabs->stops[k]>x)return l->tabs->stops[k]-x;
        int tab=w*8;return tab-x%tab;
    }
    int a=w+r.letter+((c==' '||c==0xa0)?r.word:0);return a>0?a:0;
}
static void measure_line(NsPangoLayout *l,Line *v){
    v->asc=l->font.em*3/4;v->desc=l->font.em-v->asc;
    for(int i=v->pub.start_index,end=i+v->pub.length;i<end;){
        Run r=run_at(l,i);rune(l->text,end,&i);
        int asc=r.shape?-r.rect.y:r.font.em*3/4+r.rise;
        int desc=r.shape?r.rect.y+r.rect.height:r.font.em-r.font.em*3/4-r.rise;
        if(asc>v->asc)v->asc=asc;
        if(desc>v->desc)v->desc=desc;
    }
    if(l->nlines>1){Line *p=&l->lines[l->nlines-2];int64_t delta=p->asc+p->desc;
        if(l->spacing>0)delta=(int64_t)((p->asc+p->desc)*l->spacing)+p->asc-v->asc;
        if(delta<1)delta=1;
        require((int64_t)p->top+delta+v->asc+v->desc<INT_MAX-U,"layout height overflow");v->top=p->top+(int)delta;
    }
}
static void add_line(NsPangoLayout *l,int a,int b,int width,int paragraph){
    require(l->nlines<MAX_LINES,"line limit exceeded");
    if(l->nlines==l->capacity){
        int cap=l->capacity?l->capacity*2:8;Line *p=realloc(l->lines,(size_t)cap*sizeof *p);require(p!=NULL,"line allocation failed");l->lines=p;l->capacity=cap;
    }
    Line *v=&l->lines[l->nlines++];*v=(Line){.pub={.layout=l,.start_index=a,.length=b-a,.is_paragraph_start=paragraph,.resolved_dir=NS_PANGO_DIRECTION_LTR},.width=width};
    measure_line(l,v);
}
static void ensure(NsPangoLayout *l){
    if(!l->dirty)return;
    l->nlines=0;
    int start=0,paragraph=1;
    for(;;){
        int p=start,x=0,last=-1,lastx=0;
        while(p<l->len){
            int next=p;unsigned c=rune(l->text,l->len,&next);
            if(c=='\n'||c=='\r')break;
            int w=advance(l,c,x,p);
            require(x<=INT_MAX-w,"line width overflow");
            int avail=l->width;
            if(avail>=0&&paragraph&&l->indent>0)avail=avail>l->indent?avail-l->indent:0;
            if(avail>=0&&l->wrap!=NS_PANGO_WRAP_NONE&&x+w>avail&&p>start&&run_at(l,p).allow){
                if(l->wrap!=NS_PANGO_WRAP_CHAR&&last>start){p=last;x=lastx;break;}
                if(l->wrap!=NS_PANGO_WRAP_WORD)break;
                /* Word mode preserves an overlong unbreakable word. */
            }
            x+=w;p=next;
            if((c==' '||c=='\t'||c=='-')&&run_at(l,p-1).allow){last=p;lastx=x;if(avail>=0&&l->wrap==NS_PANGO_WRAP_WORD&&x>avail)break;}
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
    int offset=v->pub.is_paragraph_start?l->indent:0;
    int spare=l->width>v->width+offset?l->width-v->width-offset:0;
    return offset+(l->align==NS_PANGO_ALIGN_RIGHT?spare:l->align==NS_PANGO_ALIGN_CENTER?spare/2:0);
}
int ns_pango_layout_get_baseline(NsPangoLayout *l){ensure(l);return l->lines[0].asc;}
int ns_pango_layout_get_line_count(NsPangoLayout *l){ensure(l);return l->nlines;}
NsPangoLayoutLine *ns_pango_layout_get_line_readonly(NsPangoLayout *l,int i){ensure(l);return i<0||i>=l->nlines?NULL:&l->lines[i].pub;}
void ns_pango_layout_get_size(NsPangoLayout *l,int *w,int *h){
    ensure(l);int right=0;for(int i=0;i<l->nlines;i++){Line *v=&l->lines[i];int x=align_x(l,v)+v->width;if(x>right)right=x;}
    if(w)*w=right;
    Line *last=&l->lines[l->nlines-1];if(h)*h=last->top+last->asc+last->desc;
}
void ns_pango_layout_get_pixel_size(NsPangoLayout *l,int *w,int *h){int a,b;ns_pango_layout_get_size(l,&a,&b);if(w)*w=NS_PANGO_PIXELS_CEIL(a);if(h)*h=NS_PANGO_PIXELS_CEIL(b);}
void ns_pango_layout_get_extents(NsPangoLayout *l,NsPangoRectangle *ink,NsPangoRectangle *logical){
    int w,h;ns_pango_layout_get_size(l,&w,&h);NsPangoRectangle r={0,0,w,h};if(ink)*ink=r;if(logical)*logical=r;
}
void ns_pango_layout_get_pixel_extents(NsPangoLayout *l,NsPangoRectangle *ink,NsPangoRectangle *logical){
    int w,h;ns_pango_layout_get_pixel_size(l,&w,&h);NsPangoRectangle r={0,0,w,h};if(ink)*ink=r;if(logical)*logical=r;
}
void ns_pango_layout_line_get_extents(NsPangoLayoutLine *p,NsPangoRectangle *ink,NsPangoRectangle *logical){
    Line *v=as_line(p);NsPangoRectangle r={0,-v->asc,v->width,v->asc+v->desc};if(ink)*ink=r;if(logical)*logical=r;
}
void ns_pango_layout_line_index_to_x(NsPangoLayoutLine *p,int index,int trailing,int *out){
    NsPangoLayout *l=p->layout;int i=p->start_index,end=i+p->length,x=0;index=clamp(index,i,end);
    while(i<end){int next=i;unsigned c=rune(l->text,end,&next);if(i>=index&&(!trailing||i>index))break;if(index>i&&index<next&&!trailing)break;x+=advance(l,c,x,i);i=next;}
    if(out)*out=x;
}
int ns_pango_layout_line_x_to_index(NsPangoLayoutLine *p,int target,int *index,int *trailing){
    NsPangoLayout *l=p->layout;int i=p->start_index,end=i+p->length,x=0;
    if(target<0){if(index)*index=i;if(trailing)*trailing=0;return 0;}
    while(i<end){int next=i;unsigned c=rune(l->text,end,&next);int w=advance(l,c,x,i);if(target<x+w){if(index)*index=i;if(trailing)*trailing=target-x>=w/2;return 1;}x+=w;i=next;}
    if(index)*index=end;
    if(trailing)*trailing=0;
    return target==x;
}
static int find_line(NsPangoLayout *l,int index){
    ensure(l);for(int i=0;i<l->nlines-1;i++)if(index<l->lines[i+1].pub.start_index)return i;return l->nlines-1;
}
void ns_pango_layout_index_to_line_x(NsPangoLayout *l,int index,int trailing,int *line,int *x){
    int i=find_line(l,index);if(line)*line=i;ns_pango_layout_line_index_to_x(&l->lines[i].pub,index,trailing,x);
}
void ns_pango_layout_index_to_pos(NsPangoLayout *l,int index,NsPangoRectangle *p){
    int i,x;ns_pango_layout_index_to_line_x(l,index,0,&i,&x);Line *v=&l->lines[i];
    int w=0,end=v->pub.start_index+v->pub.length;if(index>=v->pub.start_index&&index<end){int j=index;w=advance(l,rune(l->text,end,&j),x,index);}
    *p=(NsPangoRectangle){align_x(l,v)+x,v->top,w,v->asc+v->desc};
}
int ns_pango_layout_xy_to_index(NsPangoLayout *l,int x,int y,int *index,int *trailing){
    ensure(l);int i=0;while(i+1<l->nlines&&y>=l->lines[i+1].top)i++;Line *v=&l->lines[i];int inside=ns_pango_layout_line_x_to_index(&v->pub,x-align_x(l,v),index,trailing);return y>=0&&y<v->top+v->asc+v->desc&&inside;
}
NsPangoLayoutIter *ns_pango_layout_get_iter(NsPangoLayout *l){ensure(l);NsPangoLayoutIter *it=alloc(sizeof *it);it->layout=ns_pango_layout_ref(l);return it;}
void ns_pango_layout_iter_free(NsPangoLayoutIter *it){if(it){ns_pango_layout_unref(it->layout);free(it);}}
int ns_pango_layout_iter_next_line(NsPangoLayoutIter *it){if(it->line+1>=ns_pango_layout_get_line_count(it->layout))return 0;it->line++;return 1;}
NsPangoLayoutLine *ns_pango_layout_iter_get_line_readonly(NsPangoLayoutIter *it){return ns_pango_layout_get_line_readonly(it->layout,it->line);}
int ns_pango_layout_iter_get_baseline(NsPangoLayoutIter *it){Line *v=line_at(it->layout,it->line);return v->top+v->asc;}
void ns_pango_layout_iter_get_line_extents(NsPangoLayoutIter *it,NsPangoRectangle *ink,NsPangoRectangle *logical){
    NsPangoLayout *l=it->layout;Line *v=line_at(l,it->line);NsPangoRectangle r={align_x(l,v),v->top,v->width,v->asc+v->desc};if(ink)*ink=r;if(logical)*logical=r;
}
/* Append horizontal pixel runs as paths; at native size they are exact
 * 1px rectangles. The current gfx source, operator, CTM and clip apply. */
static void glyph_path(gfx_t *g,const Run *run,unsigned c,double x,double y){
    if(c==' '||c=='\t'||c==0xa0)return;
    int idx=c>=0x20&&c<=0x7e?(int)c-0x20:c>=0xa0&&c<=0xff?(int)c-0xa0+95:-1;
    const unsigned char *rows=idx<0?NULL:(run->font.weight>=NS_PANGO_WEIGHT_BOLD?bitmap_bold[idx]:bitmap_normal[idx]);
    double scale=run->font.em/(16.0*U);
    for(int r=0;r<16;r++){
        unsigned bits=rows?rows[r]:(r==1||r==14?0x7e:r>1&&r<14?0x42:0);
        double slant=run->font.style==NS_PANGO_STYLE_NORMAL?0:(12-r)*scale/5;
        for(int col=0;col<8;){if(!(bits&(0x80u>>col))){col++;continue;}int a=col;while(col<8&&(bits&(0x80u>>col)))col++;gfx_rectangle(g,x+a*scale+slant,y+r*scale,(col-a)*scale,scale);}
    }
}
static void line_path(gfx_t *g,Line *v,double x,double y,int fill){
    NsPangoLayout *l=v->pub.layout;int p=v->pub.start_index,end=p+v->pub.length,offset=0;
    while(p<end){int start=p;unsigned c=rune(l->text,end,&p);Run r=run_at(l,start);int w=advance(l,c,offset,start);double gx=x+offset/(double)U,gy=y+(v->asc-r.font.em*3/4-r.rise)/(double)U;
        if(fill&&r.bg){gfx_save(g);gfx_set_source_rgba(g,r.bg_rgb[0]/65535.,r.bg_rgb[1]/65535.,r.bg_rgb[2]/65535.,r.bg_alpha/65535.);gfx_rectangle(g,gx,y,w/(double)U,(v->asc+v->desc)/(double)U);gfx_fill(g);gfx_restore(g);}
        if(!r.shape){if(fill&&r.fg){gfx_save(g);gfx_set_source_rgba(g,r.rgb[0]/65535.,r.rgb[1]/65535.,r.rgb[2]/65535.,r.alpha/65535.);}
            glyph_path(g,&r,c,gx,gy);
            if(r.under)gfx_rectangle(g,gx,gy+r.font.em*0.8125/U,w/(double)U,1);
            if(r.over)gfx_rectangle(g,gx,gy,w/(double)U,1);
            if(r.strike)gfx_rectangle(g,gx,gy+r.font.em*0.45/U,w/(double)U,1);
            if(fill){gfx_fill(g);if(r.fg)gfx_restore(g);}
        }
        offset+=w;
    }
}
static void draw(gfx_t *g,NsPangoLayout *l,Line *only,int path_only){
    double x=0,y=0;if(gfx_has_current_point(g))gfx_get_current_point(g,&x,&y);ensure(l);
    gfx_path_t *old=NULL;if(!path_only){old=gfx_copy_path(g);gfx_new_path(g);}
    if(only)line_path(g,only,x,y-only->asc/(double)U,!path_only);
    else for(int i=0;i<l->nlines;i++){Line *v=&l->lines[i];line_path(g,v,x+align_x(l,v)/(double)U,y+v->top/(double)U,!path_only);}
    if(!path_only){gfx_new_path(g);if(old){gfx_append_path(g,old);gfx_path_destroy(old);}}
}
void ns_pango_gfx_show_layout(gfx_t *g,NsPangoLayout *l){draw(g,l,NULL,0);}
void ns_pango_gfx_show_layout_line(gfx_t *g,NsPangoLayoutLine *p){draw(g,p->layout,as_line(p),0);}
void ns_pango_gfx_layout_path(gfx_t *g,NsPangoLayout *l){draw(g,l,NULL,1);}
void ns_pango_layout_line_get_x_ranges(NsPangoLayoutLine *p,int start,int end,int **ranges,int *n){
    int lo=p->start_index,hi=lo+p->length;start=clamp(start,lo,hi);end=clamp(end,lo,hi);*ranges=NULL;*n=0;if(end<=start)return;
    *ranges=alloc(2*sizeof(int));*n=1;ns_pango_layout_line_index_to_x(p,start,0,*ranges);ns_pango_layout_line_index_to_x(p,end,0,*ranges+1);
    int off=align_x(p->layout,as_line(p));(*ranges)[0]+=off;(*ranges)[1]+=off;
}
void ns_pango_get_log_attrs(const char *text,int len,int level,NsPangoLanguage *lang,NsPangoLogAttr *attrs,int n){
    (void)level;(void)lang;if(len<0)len=(int)strlen(text);if(n<=0)return;memset(attrs,0,(size_t)n*sizeof *attrs);
    int p=0,i=0,prevwhite=1;unsigned prev=0;
    while(p<len&&i<n-1){unsigned c=rune(text,len,&p);int white=c==' '||c=='\t'||c=='\r'||c=='\n';NsPangoLogAttr *a=&attrs[i++];a->is_char_break=a->is_cursor_position=1;a->is_white=white;a->is_expandable_space=c==' ';a->is_word_start=prevwhite&&!white;a->is_word_end=!prevwhite&&white;a->is_word_boundary=a->is_word_start||a->is_word_end;a->is_line_break=prevwhite||prev=='-';a->is_mandatory_break=prev=='\n';prevwhite=white;prev=c;}
    attrs[i].is_line_break=attrs[i].is_mandatory_break=attrs[i].is_cursor_position=attrs[i].is_char_break=1;attrs[i].is_word_end=!prevwhite;
}
const NsPangoLogAttr *ns_pango_layout_get_log_attrs_readonly(NsPangoLayout *l,int *n){
    int count=1;for(int p=0;p<l->len;){rune(l->text,l->len,&p);count++;}
    free(l->logs);l->logs=alloc((size_t)count*sizeof *l->logs);l->nlogs=count;ns_pango_get_log_attrs(l->text,l->len,0,NULL,l->logs,count);if(n)*n=count;return l->logs;
}
const char *ns_pango_version_string(void){return "weststar-i486-bitmap-W04b";}
