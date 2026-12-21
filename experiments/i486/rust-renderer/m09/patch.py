"""Build an independent M09 copy of the actual generated M08 source."""
import re,shutil,sys
from pathlib import Path
src,dst=map(Path,sys.argv[1:3])
assert not dst.exists()
shutil.copytree(src,dst)
here=Path(__file__).parent
def once(s,a,b):
    assert s.count(a)==1,(a,s.count(a))
    return s.replace(a,b,1)
# The type change deliberately makes missed direct consumers a compile error.
p=dst/'css.h';s=p.read_text()
s=once(s,'typedef struct ns_style {\n    ns_css_value **values; /* M03: independently refcounted vector */',
       '#include "m09-vector.h"\n\ntypedef struct ns_style {\n    m09_vector *vector;')
s=once(s,'} ns_style;','''} ns_style;

static inline ns_css_value *ns_style_get(const ns_style *s, unsigned prop)
{
    return m09_vector_get(s->vector, prop);
}
ns_css_value **m09_style_write_slot(ns_style *s, unsigned prop);''')
p.write_text(s)
shutil.copyfile(here/'vector.h',dst/'m09-vector.h')
p=dst/'css.c';s=p.read_text()
a=s.index('typedef struct {\n    unsigned refs;\n    ns_css_value *slots[NS_CSS_PROP_COUNT];\n} m03_vector;')
b=s.index('/* Allocates a private style shell',a)
s=s[:a]+(here/'storage.inc').read_text()+'\n'+s[b:]
s=once(s,'s->values = m03_values_new();','s->vector = m03_values_new();')
s=once(s,'m03_values_drop(s->values);\n    s->values = NULL;','m03_values_drop(s->vector);\n    s->vector = NULL;')
s=once(s,'c->values = m03_values_share(s->values);','c->vector = m03_values_share(s->vector);')
# Freeze once the new style (and pseudo styles) is finalized, BEFORE publishing
# in the sharing cache or style map. Forced-none copies are compacted too.
s=once(s,'        if (share_put) {\n            share_key_t *k', '        m09_freeze_tree(s);\n        if (share_put) {\n            share_key_t *k')
# Real ownership test sits in CSS TU and uses existing allocation and COW.
s+='\n'+(here/'probe.inc').read_text()
p.write_text(s)
# COW must precede all frees/replacements in animation (not merely the slot
# assignment). Retain base before dropping the old reference as before.
p=dst/'anim.c';s=p.read_text()
s=once(s,'    ns_css_value_free(st->values[prop]);\n    st->values[prop] =','    (void)m09_style_write_slot(st, prop);\n    ns_css_value_free(st->values[prop]);\n    st->values[prop] =')
s=once(s,'    ns_css_value *base = st->values[prop];\n    if (base == current) return;', '    ns_css_value *base = st->values[prop];\n    if (base == current) return;\n    (void)m09_style_write_slot(st, prop);')
p.write_text(s)
# Convert only CSS style consumers. Balanced indices cover e.g. sides[i].width.
# The non-style hash-table implementation is explicitly excluded.
pat=re.compile(r'\b([A-Za-z_]\w*(?:(?:->|\.)[A-Za-z_]\w*)*)->values\[')
def convert(s):
    out=[];i=0;reads=writes=0
    while (m:=pat.search(s,i)):
        j=m.end();depth=1
        while depth:
            if s[j]=='[':depth+=1
            elif s[j]==']':depth-=1
            j+=1
        expr=s[m.end():j-1]
        assert '->values[' not in expr,expr
        write=bool(re.match(r'\s*=(?!=)',s[j:]))
        out.extend([s[i:m.start()],f'(*m09_style_write_slot({m[1]}, {expr}))' if write else f'ns_style_get({m[1]}, {expr})'])
        reads+=not write;writes+=write;i=j
    out.append(s[i:])
    return ''.join(out),reads,writes
for name in ('css.h','css.c','layout.c','paint.c','anim.c','selection.c'):
    p=dst/name;s=p.read_text();s,r,w=convert(s)
    assert r>0,(name,r,w)
    assert '->values[' not in s,name
    print(f'M09 ACCESSORS {name} reads={r} writes={w}')
    p.write_text(s)
# Census the actual vector allocation, preserving existing bucket semantics.
p=dst/'m08-census.c';s=p.read_text()
s=once(s,'typedef struct {unsigned refs;ns_css_value *slots[NS_CSS_PROP_COUNT];} M03Vector;','/* M09 vectors are directly owned allocations. */')
s=once(s,'if(s->values&&add(c->vector_seen,s->values)){','if(s->vector&&add(c->vector_seen,s->vector)){')
s=once(s,'claim(c,STYLE_VECTOR,(const char *)s->values- offsetof(M03Vector,slots));'.replace('- offsetof','-offsetof'),'claim(c,STYLE_VECTOR,s->vector);')
s=once(s,'sizeof(M03Vector)','sizeof(m09_vector)+NS_CSS_PROP_COUNT*sizeof(void *)')
s,_,_=convert(s)
(dst/'m09-census.c').write_text(s)
