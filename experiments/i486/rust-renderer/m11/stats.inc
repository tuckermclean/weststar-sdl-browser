/* Diagnostic builds only: count live selector compound header ownership.
 * All four real allocator-request sizes are independently obtained from M05.
 * Payload allocation sites are reported by the full-site profiler separately. */
#ifdef M11_DIAG
extern int m05_lookup(const void *,size_t *,size_t *);
static size_t m11_counts[4],m11_size[4];
static unsigned m11_errors;
static void m11_new(ns_css_simple *s)
{
    if (!m11_size[0]) {
        const void *p[]={s->classes,s->class_lens,s->attrs,s->pseudos};
        for(unsigned i=0;i<4;i++){
            size_t u=0;
            if(!m05_lookup(p[i],&m11_size[i],&u)||u<m11_size[i])m11_errors++;
        }
    }
    ++m11_counts[0];
}
#define M11_NEW(s) m11_new(s)
#define M11_PUSH(s,field) do {if(!(s)->field->len) ++m11_counts[M11_IDX_##field];}while(0)
#define M11_IDX_classes 1
#define M11_IDX_attrs 2
#define M11_IDX_pseudos 3
static void m11_free(ns_css_simple *s)
{
    unsigned pop[]={1,s->classes->len!=0,s->attrs->len!=0,s->pseudos->len!=0};
    for(unsigned i=0;i<4;i++) {if(m11_counts[i]<pop[i])m11_errors++;else m11_counts[i]-=pop[i];}
}
#define M11_FREE(s) m11_free(s)
void m11_stats(const char *phase)
{
    size_t all=m11_counts[0],cl=m11_counts[1],at=m11_counts[2],ps=m11_counts[3];
    size_t eager=all*(m11_size[0]+m11_size[1]+m11_size[2]+m11_size[3]);
    size_t populated=cl*(m11_size[0]+m11_size[1])+at*m11_size[2]+ps*m11_size[3];
    size_t singleton=M11_COMPACT?(m11_size[0]+m11_size[1]+m11_size[2]+m11_size[3]):0;
    fprintf(stderr,"M11_HEADERS phase=%s compact=%d compounds=%zu classes=%zu attrs=%zu pseudos=%zu ptr_size=%zu lens_size=%zu attr_size=%zu pseudo_size=%zu eager=%zu populated=%zu singleton=%zu actual=%zu errors=%u\n",
        phase,M11_COMPACT,all,cl,at,ps,m11_size[0],m11_size[1],m11_size[2],m11_size[3],eager,populated,singleton,M11_COMPACT?populated+singleton:eager,m11_errors);
}
#else
#define M11_NEW(s) ((void)0)
#define M11_PUSH(s,field) ((void)0)
#define M11_FREE(s) ((void)0)
#endif
