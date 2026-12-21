"""Instrument the real M15 painter. Keep 400px default; opt-in margins are experiments."""
from pathlib import Path
import re, sys
s=Path(sys.argv[1]).read_text()
def once(a,b):
    global s
    assert s.count(a)==1,(a,s.count(a))
    s=s.replace(a,b,1)
once('#include "video.h"', '#include "video.h"\n#include <time.h>\n#include <stdint.h>\n'+r'''
/* Diagnostic only, single-threaded static renderer. Exclusive stage time:
 * when a nested stage begins/ends, charge elapsed time to the previous stage.
 * No per-pixel clocks, no allocation, no instrumentation time in A/B runs. */
enum m16_stage { M16_OTHER, M16_WALK, M16_STACK, M16_BLOCK, M16_INLINE,
    M16_LAYOUT, M16_TEXT, M16_MARKER, M16_IMAGE, M16_EFFECT, M16_DEFER,
    M16_STAGES };
static const char *const m16_names[]={"other","walk","stack","block","inline",
    "layout","text","marker","image","effect","defer"};
static int m16_enabled, m16_current;
static uint64_t m16_ns[M16_STAGES],m16_last,m16_start;
static unsigned m16_count[M16_STAGES],m16_culled,m16_own_off;
static unsigned m16_pass;
static uint64_t m16_now(void){
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC,&t);
    return (uint64_t)t.tv_sec*1000000000u+(uint64_t)t.tv_nsec;
}
static void m16_charge(uint64_t now){
    m16_ns[m16_current]+=now-m16_last;
    m16_last=now;
}
typedef struct { int previous; } m16_scope;
static inline m16_scope m16_enter(int stage){
    if(!m16_enabled)return (m16_scope){-1};
    m16_charge(m16_now());
    int old=m16_current;
    m16_current=stage;
    m16_count[stage]++;
    return (m16_scope){old};
}
static inline void m16_exit(m16_scope *scope){
    if(scope->previous<0)return;
    m16_charge(m16_now());
    m16_current=scope->previous;
}
#define M16_SCOPE(stage) m16_scope m16_guard __attribute__((cleanup(m16_exit)))=m16_enter(M16_##stage)
static void m16_begin(void){
    m16_enabled=getenv("M16_PROFILE")!=NULL;
    if(!m16_enabled)return;
    memset(m16_ns,0,sizeof m16_ns);
    memset(m16_count,0,sizeof m16_count);
    m16_culled=m16_own_off=0;
    m16_current=M16_OTHER;
    m16_start=m16_last=m16_now();
}
static void m16_report(double y0,double y1,double margin){
    if(!m16_enabled)return;
    uint64_t now=m16_now();m16_charge(now);
    m16_enabled=0;
    fprintf(stderr,"M16 PAINT pass=%u clip0=%.0f clip1=%.0f margin=%.0f total_ns=%llu culled=%u own_off=%u",
        ++m16_pass,y0,y1,margin,(unsigned long long)(now-m16_start),m16_culled,m16_own_off);
    for(int i=0;i<M16_STAGES;i++)
        fprintf(stderr," %s_ns=%llu %s_n=%u",m16_names[i],(unsigned long long)m16_ns[i],
            m16_names[i],m16_count[i]);
    fputc('\n',stderr);
}
''')
def scope(name,stage):
    global s
    # Actual definition only (not forward declarations or calls).
    pat=r'(?m)^'+name+r'\([^;{}]*?\)\n\{\n'
    s,n=re.subn(pat,lambda m:m[0]+f'    M16_SCOPE({stage});\n',s)
    assert n==1,(name,n)
for name,category in [
    ('paint_walk','WALK'),('paint_block','BLOCK'),('paint_inline','INLINE'),
    ('paint_inline_make_layout','LAYOUT'),('paint_show_layout','TEXT'),
    ('paint_show_layout_line','TEXT'),('paint_marker','MARKER'),
    ('paint_image','IMAGE'),('paint_video','IMAGE'),('paint_svg','IMAGE'),
    ('paint_math','IMAGE'),('paint_group_clip','EFFECT'),('filter_layer_begin','EFFECT'),
    ('filter_layer_end','EFFECT'),('paint_3d_root','EFFECT'),('paint_flush_deferred','DEFER')]:
    scope(name,category)
once('''            top > g_paint_clip_y1 + g_paint_cull_margin)
            return;''','''            top > g_paint_clip_y1 + g_paint_cull_margin) {
            if(m16_enabled)m16_culled++;
            return;
        }''')
once('''    gboolean group_clipped = grouped && !has_transform &&''','''    if(m16_enabled && box_offscreen)m16_own_off++;
    gboolean group_clipped = grouped && !has_transform &&''')
once('    guint n_children = 0;\n    for (const ns_box *c = b->first_child;', '''    m16_scope m16_sort=m16_enter(M16_STACK);
    guint n_children = 0;
    for (const ns_box *c = b->first_child;''')
once('''        qsort(entries, n_children, sizeof(paint_entry), paint_entry_cmp);
    const char *ovx''','''        qsort(entries, n_children, sizeof(paint_entry), paint_entry_cmp);
    m16_exit(&m16_sort);
    const char *ovx''')
once('''    if (own_layer_scope) {
        saved_layer_list = g_paint_deferred_list;''','''    if (own_layer_scope) {
        M16_SCOPE(STACK);
        saved_layer_list = g_paint_deferred_list;''')
# Deliberate opt-in, never silently select a tighter margin.
once('''ns_paint(gfx_t *cr, const ns_box *root, const char *highlight_query)
{
    ns_paint_list_ordinals_begin();''','''ns_paint(gfx_t *cr, const ns_box *root, const char *highlight_query)
{
    const char *margin=getenv("M16_CULL_MARGIN");
    g_paint_cull_margin=margin && !strcmp(margin,"64") ? 64.0 : 400.0;
    m16_begin();
    ns_paint_list_ordinals_begin();''')
once('''    ns_paint_list_ordinals_end();
}

/* Like ns_paint, but also highlights''','''    ns_paint_list_ordinals_end();
    m16_report(g_paint_clip_y0,g_paint_clip_y1,g_paint_cull_margin);
    g_paint_cull_margin=400.0;
}

/* Like ns_paint, but also highlights''')
Path(sys.argv[2]).write_text(s)
