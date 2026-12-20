/* M02 diagnostic-only live allocation accounting. Single-threaded C02a worker.
 * Linker interposition observes wrapped calls, not every libc-internal or mmap
 * allocation. Store bookkeeping out of band; never change allocator requests.
 */
#define _GNU_SOURCE
#include <errno.h>
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <malloc.h>
#include <sys/resource.h>

#define NS 8192u
#define NT (1u<<18)
#define NP 13u
static const char *const names[NP]={"startup","input","html_parse","dom_ownership","setup","stylesheet_parse","cascade","layout","release","surface","paint","output","cleanup"};
typedef struct { uintptr_t pc; unsigned phase; uint64_t live,usable,peak,calls,requested; unsigned count; } Site;
typedef struct { uintptr_t ptr; size_t requested,usable; unsigned site; } Alloc;
static Site sites[NS];
static Alloc table[NT];
static uint64_t origins[NP],origin_usable[NP],origin_peak[NP],peak_origins[NP];
static unsigned origin_count[NP],live_count,peak_count,phase,peak_phase,depth;
static uint64_t live,usable,peak,peak_usable,interval_peak,allocs,frees,unknown_frees,unknown_reallocs,dropped,site_dropped,zero_reallocs,errors;
#define NOINLINE __attribute__((noinline,noclone))
#define PC ((uintptr_t)__builtin_return_address(0))
static unsigned hash(uintptr_t ptr,unsigned mask) {
    uint32_t x=(uint32_t)(ptr>>2);
    x ^= x>>16; x *= UINT32_C(0x7feb352d); x ^= x>>15;
    return x&mask;
}
static unsigned find(uintptr_t p) {
    unsigned i=hash(p,NT-1);
    for(unsigned k=0;k<NT;k++,i=(i+1)&(NT-1)){
        if(!table[i].ptr||table[i].ptr==p)return i;
    }
    return NT;
}
static unsigned site_for(uintptr_t pc) {
    unsigned i=hash(pc^((uintptr_t)phase<<20),NS-1);
    for(unsigned k=0;k<NS;k++,i=(i+1)&(NS-1)){
        if(i==0)continue;
        if(!sites[i].pc){sites[i].pc=pc;sites[i].phase=phase;return i;}
        if(sites[i].pc==pc&&sites[i].phase==phase)return i;
    }
    site_dropped++;return 0;
}
static void remember_peak(void){
    if(live>interval_peak)interval_peak=live;
    if(live>peak){
        peak=live;peak_usable=usable;peak_phase=phase;peak_count=live_count;
        memcpy(peak_origins,origins,sizeof origins);
    }
}
static void add(void *p,size_t n,unsigned site,uintptr_t pc) {
    if(!p)return;
    if(live_count>=NT*3/4){dropped++;return;}
    unsigned i=find((uintptr_t)p);
    if(i==NT){dropped++;return;}
    if(table[i].ptr){errors++;return;}
    if(!site)site=site_for(pc);
    Site *s=&sites[site];unsigned owner=site?s->phase:phase;
    if(!site){dropped++;return;}
    size_t u=malloc_usable_size(p);
    if(u<n)errors++;
    table[i]=(Alloc){(uintptr_t)p,n,u,site};
    live+=n;usable+=u;live_count++;allocs++;
    origins[owner]+=n;origin_usable[owner]+=u;origin_count[owner]++;
    if(origins[owner]>origin_peak[owner])origin_peak[owner]=origins[owner];
    s->live+=n;s->usable+=u;s->count++;s->calls++;s->requested+=n;
    if(s->live>s->peak)s->peak=s->live;
    remember_peak();
}
static void erase(unsigned i) {
    Alloc a=table[i];Site *s=&sites[a.site];unsigned owner=s->phase;
    live-=a.requested;usable-=a.usable;live_count--;frees++;
    origins[owner]-=a.requested;origin_usable[owner]-=a.usable;origin_count[owner]--;
    s->live-=a.requested;s->usable-=a.usable;s->count--;
    /* Back-shift by reinserting the remainder of this probe cluster. */
    table[i].ptr=0;
    unsigned j=(i+1)&(NT-1);
    while(table[j].ptr){
        Alloc b=table[j];table[j].ptr=0;
        unsigned dst=find(b.ptr);
        if(dst==NT){errors++;break;}
        table[dst]=b;j=(j+1)&(NT-1);
    }
}
static unsigned before_realloc(void *p){
    if(!p)return NT;
    unsigned i=find((uintptr_t)p);
    return i<NT&&table[i].ptr?i:NT;
}
static void after_realloc(unsigned i,int had,size_t n,void *q,uintptr_t pc,int zero_frees){
    if(had&&i==NT)unknown_reallocs++;
    /* ns_realloc(...,0) explicitly frees; libc zero+NULL is ambiguous. */
    if(!q&&n==0&&had&&!zero_frees){zero_reallocs++;return;}
    if(!q&&!(had&&n==0&&zero_frees))return;
    unsigned site=0;
    if(i<NT){site=table[i].site;erase(i);}
    add(q,n,site,pc);
}
static void forget(void *p){
    if(!p)return;
    unsigned i=find((uintptr_t)p);
    if(i<NT&&table[i].ptr)erase(i);else unknown_frees++;
}
void *__real_malloc(size_t);
void *__real_calloc(size_t,size_t);
void *__real_realloc(void *,size_t);
void __real_free(void *);
char *__real_strdup(const char *);
char *__real_strndup(const char *,size_t);

#define WRAP1(name) void *__real_##name(size_t); NOINLINE void *__wrap_##name(size_t n) { \
    uintptr_t pc=PC;int outer=!depth;depth++;void *p=__real_##name(n); \
    if(outer)add(p,n,0,pc);depth--;return p; }
#define WRAP2(name) void *__real_##name(size_t,size_t); NOINLINE void *__wrap_##name(size_t a,size_t b) { \
    uintptr_t pc=PC;int outer=!depth;depth++;void *p=__real_##name(a,b); \
    if(outer&&(!b||a<=SIZE_MAX/b))add(p,a*b,0,pc);depth--;return p; }
#define WRAPR(name,zero_frees) void *__real_##name(void *,size_t); NOINLINE void *__wrap_##name(void *p,size_t n) { \
    uintptr_t pc=PC;int outer=!depth,had=p!=NULL;unsigned idx=outer?before_realloc(p):NT;depth++; \
    void *q=__real_##name(p,n);if(outer)after_realloc(idx,had,n,q,pc,zero_frees);depth--;return q; }
#define WRAPF(name) void __real_##name(void *); NOINLINE void __wrap_##name(void *p){ \
    int outer=!depth;depth++;if(outer)forget(p);__real_##name(p);depth--; }
WRAP1(malloc)
WRAP2(calloc)
WRAPR(realloc,0)
WRAPF(free)
NOINLINE char *__wrap_strdup(const char *s){uintptr_t pc=PC;int outer=!depth;depth++;char *p=__real_strdup(s);if(outer&&p)add(p,strlen(p)+1,0,pc);depth--;return p;}
NOINLINE char *__wrap_strndup(const char *s,size_t n){uintptr_t pc=PC;int outer=!depth;depth++;char *p=__real_strndup(s,n);if(outer&&p)add(p,strlen(p)+1,0,pc);depth--;return p;}

#ifndef M02_LIBC_ONLY
WRAP1(ns_malloc)
WRAP1(ns_malloc0)
WRAP1(ns_try_malloc)
WRAP1(ns_try_malloc0)
WRAP2(ns_malloc_n)
WRAP2(ns_malloc0_n)
WRAP2(ns_try_malloc_n)
WRAP2(ns_try_malloc0_n)
WRAPR(ns_realloc,1)
WRAPF(ns_free)
void *__real_ns_realloc_n(void *,size_t,size_t);
NOINLINE void *__wrap_ns_realloc_n(void *p,size_t a,size_t b){
    uintptr_t pc=PC;int outer=!depth,had=p!=NULL;unsigned i=outer?before_realloc(p):NT;depth++;
    void *q=__real_ns_realloc_n(p,a,b);
    if(outer&&(!b||a<=SIZE_MAX/b))after_realloc(i,had,a*b,q,pc,1);
    depth--;return q;
}
#endif

uint64_t m02_live(void){return live;}
uint64_t m02_peak(void){return peak;}
unsigned m02_errors(void){return (unsigned)(errors+dropped+site_dropped+zero_reallocs);}
static void rss(long *r,long *a){
    FILE *f=fopen("/proc/self/smaps_rollup","r");
    if(!f)return;
    char line[256];
    while(fgets(line,sizeof line,f)){
        if(sscanf(line,"Rss: %ld",r)==1)continue;
        if(sscanf(line,"Anonymous: %ld",a)==1)continue;
    }
    fclose(f);
}
void m02_mark(const char *name,unsigned next) {
    int saved=errno;depth++;
    uint64_t sum=0,usum=0;unsigned nsum=0;
    for(unsigned i=0;i<NS;i++){sum+=sites[i].live;usum+=sites[i].usable;nsum+=sites[i].count;}
    if(sum!=live||usum!=usable||nsum!=live_count)errors++;
    sum=usum=0;nsum=0;
    for(unsigned i=0;i<NP;i++){sum+=origins[i];usum+=origin_usable[i];nsum+=origin_count[i];}
    if(sum!=live||usum!=usable||nsum!=live_count)errors++;
    long resident=-1,anon=-1;rss(&resident,&anon);
    struct rusage u={0};getrusage(RUSAGE_SELF,&u);
    fprintf(stderr,"M02_CHECK phase=%s live=%llu usable=%llu count=%u interval_peak=%llu global_peak=%llu rss_kib=%ld anon_kib=%ld hwm_kib=%ld allocs=%llu frees=%llu unknown_frees=%llu unknown_reallocs=%llu dropped=%llu site_dropped=%llu zero_reallocs=%llu errors=%llu bookkeeping_reserved=%zu\n",
        name,(unsigned long long)live,(unsigned long long)usable,live_count,
        (unsigned long long)interval_peak,(unsigned long long)peak,resident,anon,u.ru_maxrss,
        (unsigned long long)allocs,(unsigned long long)frees,(unsigned long long)unknown_frees,(unsigned long long)unknown_reallocs,
        (unsigned long long)dropped,(unsigned long long)site_dropped,(unsigned long long)zero_reallocs,(unsigned long long)errors,sizeof table+sizeof sites);
    for(unsigned i=0;i<NP;i++)
        fprintf(stderr,"M02_ORIGIN checkpoint=%s origin=%s live=%llu usable=%llu count=%u peak=%llu\n",name,names[i],
            (unsigned long long)origins[i],(unsigned long long)origin_usable[i],origin_count[i],(unsigned long long)origin_peak[i]);
    unsigned char used[NS]={0};
    for(unsigned rank=0;rank<16;rank++){
        unsigned best=0;uint64_t max=0;
        for(unsigned i=1;i<NS;i++)if(!used[i]&&sites[i].live>max){best=i;max=sites[i].live;}
        if(!best)break;
        used[best]=1;Site *s=&sites[best];
        fprintf(stderr,"M02_SITE checkpoint=%s origin=%s pc=%lx live=%llu usable=%llu count=%u peak=%llu calls=%llu requested=%llu\n",
            name,names[s->phase],(unsigned long)s->pc,(unsigned long long)s->live,(unsigned long long)s->usable,s->count,
            (unsigned long long)s->peak,(unsigned long long)s->calls,(unsigned long long)s->requested);
    }
    if(next==NP){
        fprintf(stderr,"M02_PEAK phase=%s live=%llu usable=%llu count=%u\n",names[peak_phase],(unsigned long long)peak,(unsigned long long)peak_usable,peak_count);
        for(unsigned i=0;i<NP;i++)fprintf(stderr,"M02_PEAK_ORIGIN origin=%s live=%llu\n",names[i],(unsigned long long)peak_origins[i]);
    }else if(next<NP)phase=next;else errors++;
    interval_peak=live;fflush(stderr);depth--;errno=saved;
}
