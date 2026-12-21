from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text()
a='int m13_paint(m13_doc *d,int scroll,int previous,uint8_t *rgb,size_t len,int *paint_rows){'
assert s.count(a)==1
s=s.replace(a,'''/* Called only after the completed band's temporary surface is destroyed.
 * Callback borrows RGB for this call, cannot reenter the engine.
 * Return 0 to stop notifications, not painting. */
typedef int (*m18_band_fn)(void *,const uint8_t *,size_t,int,int);
int m18_paint(m13_doc *d,int scroll,int previous,uint8_t *rgb,size_t len,int *paint_rows,m18_band_fn band,void *ctx){''')
a='        top=last;\n'
assert s.count(a)==1
s=s.replace(a,'        if(band&&!band(ctx,rgb,len,top,rows))band=NULL;\n'+a)
a='int m13_hit('
assert s.count(a)==1
s=s.replace(a,'''int m13_paint(m13_doc *d,int scroll,int previous,uint8_t *rgb,size_t len,int *paint_rows){
    return m18_paint(d,scroll,previous,rgb,len,paint_rows,NULL,NULL);
}
'''+a)
# Engine lives in out/m18; explicit absolute include search via -I m14.
s=s.replace('#include "../m14/engine.h"','#include <engine.h>')
# avoid core engine.h shadow: include path explicitly in generated source
s=s.replace('#include <engine.h>','#include "../../experiments/i486/rust-renderer/m14/engine.h"')
Path(sys.argv[2]).write_text(s)
