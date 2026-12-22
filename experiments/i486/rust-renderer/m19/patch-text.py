from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
a='    require(d==NS_PANGO_DIRECTION_LTR||d==NS_PANGO_DIRECTION_WEAK_LTR||d==NS_PANGO_DIRECTION_NEUTRAL,"RTL/vertical layout not implemented");c->dir=d;'
assert s.count(a)==1
s=s.replace(a,'''    if(d!=NS_PANGO_DIRECTION_LTR&&d!=NS_PANGO_DIRECTION_WEAK_LTR&&d!=NS_PANGO_DIRECTION_NEUTRAL){
        static int warned;
        if(!warned){warned=1;fprintf(stderr,"M19 TEXT FALLBACK: bitmap layout lacks bidi shaping/direction; using logical glyph order\\n");}
    }
    c->dir=d;''')
p.write_text(s)
