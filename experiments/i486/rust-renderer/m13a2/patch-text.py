"""Use the native bitmap strike metrics and integer pixel positions."""
from pathlib import Path
import sys
src=Path(sys.argv[1]).read_text()
def replace(a,b):
    global src
    assert src.count(a)==1,(a,src.count(a))
    src=src.replace(a,b)
a=src.index("static const T01Strike *strike(")
b=src.index("static unsigned glyph_index(",a)
src=src[:a]+'''static T01Choice choice(const NsPangoFontDescription *d){
    unsigned px=(d->em+U/2)/U;
    if(px>128)px=128;
    int face=(d->weight>=NS_PANGO_WEIGHT_BOLD?2:0)+(d->style!=NS_PANGO_STYLE_NORMAL?1:0);
    return t01_choices[d->family==FAMILY_SERIF][face][px];
}
static const T01Strike *strike(const NsPangoFontDescription *d){
    return &t01_strikes[choice(d).index];
}
'''+src[b:]
replace("return (int)((int64_t)d->em*v/strike(d)->size);","return d->em<=0?0:v*U*choice(d).scale;")
replace("return (int)((int64_t)d->em*st->glyph[glyph_index(c)].adv/(64*st->size));","return d->em<=0?0:(int)st->glyph[glyph_index(c)].adv*U*choice(d).scale/64;")
replace("double scale=run->font.em/(double)(st->size*U);","double scale=choice(&run->font).scale;")
replace("double baseline=y+font_ascent(&run->font)/(double)U;","double baseline=floor(y+font_ascent(&run->font)/(double)U+0.5);\n        x=floor(x+0.5);")
replace("double slant=run->font.style==NS_PANGO_STYLE_NORMAL?0:-(gl->y+r)*scale/5;","double slant=0; /* native italic or oblique strike */")
Path(sys.argv[2]).write_text(src)
