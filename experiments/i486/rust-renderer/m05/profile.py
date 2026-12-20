"""Reuse verified M02 wrappers, add exact live-pointer lookup and a full-site dump."""
from pathlib import Path
import sys
src,dst=sys.argv[1:3]
s=Path(src).read_text()
anchor='    if(next==NP){'
assert s.count(anchor)==1
s=s.replace(anchor,'''    if (!strcmp(name,"release") || !strcmp(name,"output")) {
        for (unsigned i=1;i<NS;i++) if (sites[i].count) {
            Site *t=&sites[i];
            fprintf(stderr,"M05_SITE phase=%s origin=%s pc=%lx live=%llu usable=%llu count=%u\\n",
                name,names[t->phase],(unsigned long)t->pc,(unsigned long long)t->live,
                (unsigned long long)t->usable,t->count);
        }
    }
'''+anchor)
anchor='    interval_peak=live;fflush(stderr);depth--;errno=saved;'
assert s.count(anchor)==1
s=s.replace(anchor, '    if(m03_style_stats)m03_style_stats(name);\n'+anchor)
s='extern void m03_style_stats(const char *) __attribute__((weak));\n'+s
s+=''' 
/* Census bookkeeping is excluded from allocation accounting by construction.
 * Called only on this single-threaded diagnostic build while idle. */
void m05_pause(void) { ++depth; }
void m05_resume(void) { if(depth) --depth; else ++errors; }
int m05_lookup(const void *p, size_t *requested, size_t *used) {
    if (!p) return 0;
    unsigned i=find((uintptr_t)p);
    if (i>=NT || table[i].ptr!=(uintptr_t)p) return 0;
    *requested=table[i].requested; *used=table[i].usable; return 1;
}
'''
Path(dst).write_text(s)
