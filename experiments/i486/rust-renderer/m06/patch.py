"""M06: sidecars for the remaining large CSS union members, all ABI users rebuilt."""
import re,shutil,sys
from pathlib import Path
base,layout,raster,dest=map(Path,sys.argv[1:])
assert not dest.exists(),dest
shutil.copytree(base,dest)
for n in ('layout','text','paint','texture'):
    p=(layout if n in ('layout','text') else raster)/(n+'.c')
    shutil.copyfile(p,dest/(n+'.c'))
types={'calc':'ns_css_calc_payload','shadow':'ns_css_shadow_list','areas':'ns_css_areas','anim':'ns_css_anim_list'}
kinds={k:'NS_CSS_V_'+k.upper() for k in types}
def once(s,a,b):
    assert s.count(a)==1,(a,s.count(a))
    return s.replace(a,b,1)
h=dest/'css.h';s=h.read_text()
start='        struct {\n            double pct;\n'
a=s.index(start,s.index('typedef struct ns_css_value {'))
b=s.index('        } calc;',a)+len('        } calc;')
old=s[a:b]
decl='typedef struct ns_css_calc_payload {\n'+old[len('        struct {\n'):-len('        } calc;')]+'} ns_css_calc_payload;\n\n'
s=once(s,old,'        ns_css_calc_payload *calc;')
s=once(s,'typedef struct ns_css_value {',decl+'typedef struct ns_css_value {')
for k,t in types.items():
    if k=='calc':continue
    s,n=re.subn(r'\b'+t+r'\s+'+k+r';',t+' *'+k+';',s)
    assert n==1,(k,n)
h.write_text(s)
# W07 already uses typed pointers for tracks/gradient/transform. Apply the same
# member-access convention here, keeping the old inline shape within each payload.
pattern=r'((?:->|\.)u\.(?:calc|shadow|areas|anim))\b'
for p in dest.rglob('*'):
    if p.suffix not in ('.c','.h') or not p.is_file():continue
    s=p.read_text()
    t,n=re.subn(pattern,r'\1[0]',s)
    if n:
        print(f'M06 member references {p.relative_to(dest)} {n}')
        p.write_text(t)
c=dest/'css.c';s=c.read_text()
for k,t in types.items():
    kind=kinds[k]
    pat=r'(?m)^(\s*)(\w+)->kind = '+kind+r';\n'
    s,n=re.subn(pat,lambda m:m[0]+m[1]+m[2]+'->u.'+k+' = g_new0('+t+', 1);\n',s)
    assert n=={'calc':4,'shadow':2,'areas':1,'anim':1}[k],(k,n)
s=once(s,'    case NS_CSS_V_TRACKS: g_free(v->u.tracks); break;',
    ''.join(f'    case {kinds[k]}: g_free(v->u.{k}); break;\n' for k in types)+'    case NS_CSS_V_TRACKS: g_free(v->u.tracks); break;')
copies=''
for k,t in types.items():
    copies+=f'    case {kinds[k]}: copy->u.{k}=g_memdup2(v->u.{k},sizeof({t}));\n'
    if k=='areas':copies+='        for (int i=0;i<v->u.areas[0].n_rects;i++) copy->u.areas[0].rects[i].name=g_strdup(v->u.areas[0].rects[i].name);\n'
    if k=='anim':copies+='        for (int i=0;i<v->u.anim[0].n;i++) copy->u.anim[0].entries[i].name=g_strdup(v->u.anim[0].entries[i].name);\n'
    copies+='        break;\n'
s=once(s,'    case NS_CSS_V_TRACKS: copy->u.tracks=',copies+'    case NS_CSS_V_TRACKS: copy->u.tracks=')
s=once(s,'    ns_css_value tmp = *fs;\n','    ns_css_value tmp = *fs;\n    ns_css_calc_payload temporary_calc = fs->u.calc[0];\n    tmp.u.calc = &temporary_calc;\n')
s=once(s,'if (v->u.shadow[0].n == 0) { g_free(v); return NULL; }','if (v->u.shadow[0].n == 0) { ns_css_value_free(v); return NULL; }')
# Replacement of a non-length font-size must drop the old value reference.
# This fixes a pre-existing lost reference and avoids leaking new calc sidecars.
s=once(s,'        out->values[NS_CSS_FONT_SIZE] = fs;','        ns_css_value_free(out->values[NS_CSS_FONT_SIZE]);\n        out->values[NS_CSS_FONT_SIZE] = fs;')
s+= '\n'+Path(__file__).with_name('payload-probe.inc').read_text()
c.write_text(s)
