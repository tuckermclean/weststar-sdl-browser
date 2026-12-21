/* In-TU acceptance probe: real storage, rank, sharing, ownership and COW. */
#define M09_CHECK(x) do { if (!(x)) { fprintf(stderr,"M09 FAIL line=%d %s\n",__LINE__,#x); return 1; } } while (0)
/* Same access mix on the dense and packed versions, timed in the same
 * qemu-i386 process. Count hits to prevent dead-code elimination. */
static unsigned m09_bench(const m09_vector *v, long long *us)
{
    unsigned ids[1024];
    for(unsigned i=0;i<1024;++i) ids[i]=(i*37u+i/13u)%NS_CSS_PROP_COUNT;
    volatile unsigned hits=0;
    long long a=ns_time_monotonic_us();
    for(unsigned pass=0;pass<2048;++pass)
        for(unsigned i=0;i<1024;++i) hits+=(m09_vector_get(v,ids[i])!=NULL);
    *us=ns_time_monotonic_us()-a;
    return hits;
}
int m09_probe(void)
{
    unsigned base_vectors=m03_live_vectors,base_links=m03_links;
    size_t base_bytes=m09_live_bytes;
    ns_style *s=ns_style_alloc();
    ns_css_value *expected[NS_CSS_PROP_COUNT]={0};
    for(unsigned i=0;i<NS_CSS_PROP_COUNT;i++) {
        if(i%11==0 || i==NS_CSS_PROP_COUNT-1) {
            expected[i]=keyword_value("test");
            *m09_style_write_slot(s,i)=expected[i];
        }
    }
    size_t dense=m09_vector_bytes(s->vector);
    long long dense_us,sparse_us;unsigned hits=m09_bench(s->vector,&dense_us);
    m09_freeze_tree(s);
    M09_CHECK(s->vector->sparse);
    size_t sparse=m09_vector_bytes(s->vector);
    M09_CHECK(m09_bench(s->vector,&sparse_us)==hits);
    printf("M09_LOOKUP reads=2097152 hits=%u dense_us=%lld sparse_us=%lld\n",hits,dense_us,sparse_us);
    M09_CHECK(sparse<dense/2);
    for(unsigned i=0;i<NS_CSS_PROP_COUNT;i++)
        M09_CHECK(ns_style_get(s,i)==expected[i]);
    ns_style *c=ns_style_clone_shared(s);
    M09_CHECK(s->vector==c->vector && s->vector->refs==2);
    ns_css_value *old=ns_style_get(c,0);
    m03_values_detach(c);
    M09_CHECK(c->vector!=s->vector && !c->vector->sparse && old->ref==1);
    ns_css_value_free(ns_style_get(c,0));
    *m09_style_write_slot(c,0)=keyword_value("changed");
    M09_CHECK(ns_style_get(s,0)==expected[0] && expected[0]->ref==0);
    *m09_style_write_slot(c,1)=keyword_value("added");
    M09_CHECK(!ns_style_get(s,1));
    m09_freeze_tree(c);
    M09_CHECK(c->vector->sparse && ns_style_get(c,1));
    ns_style_free(s);
    M09_CHECK(ns_style_get(c,NS_CSS_PROP_COUNT-1)==expected[NS_CSS_PROP_COUNT-1]);
    ns_style_free(c);
    /* Empty vectors and dense fallback at near-full occupancy. */
    s=ns_style_alloc();m09_freeze_tree(s);M09_CHECK(s->vector->sparse);
    for(unsigned i=0;i<NS_CSS_PROP_COUNT;i++) M09_CHECK(!ns_style_get(s,i));
    for(unsigned i=0;i<NS_CSS_PROP_COUNT;i++) *m09_style_write_slot(s,i)=keyword_value("full");
    m09_freeze_tree(s);M09_CHECK(!s->vector->sparse);
    for(unsigned i=0;i<NS_CSS_PROP_COUNT;i++) M09_CHECK(ns_style_get(s,i));
    ns_style_free(s);
    M09_CHECK(m03_live_vectors==base_vectors && m03_links==base_links && m09_live_bytes==base_bytes);
    printf("M09_SIZE dense_bytes=%zu sparse_bytes=%zu props=%u ptr_bytes=%zu\n",
           dense,sparse,(unsigned)NS_CSS_PROP_COUNT,sizeof(void *));
    puts("M09_PROBE_OK");return 0;
}
#undef M09_CHECK
