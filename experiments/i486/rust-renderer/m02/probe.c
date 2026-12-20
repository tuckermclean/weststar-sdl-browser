/* Deliberate known allocations with cross-phase frees and reallocs. */
#define _GNU_SOURCE
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
extern uint64_t m02_live(void),m02_peak(void);
extern unsigned m02_errors(void);
#ifndef M02_LIBC_ONLY
extern void *ns_malloc_n(size_t,size_t),*ns_realloc_n(void *,size_t,size_t);
extern void ns_free(void *);
#endif
extern void m02_mark(const char *,unsigned);
int main(void){
    uint64_t base=m02_live();
    m02_mark("start",1);
    char *p=malloc(4096);void *q=calloc(16,64);char *s=strdup("abc");
    assert(p&&q&&s);memset(p,3,4096);memset(q,4,1024);
    assert(m02_live()==base+4096+1024+4);
    m02_mark("allocated",2);
    p=realloc(p,8192);assert(p&&p[0]==3&&m02_live()==base+8192+1024+4);
    free(q);free(s);free(p);
    assert(m02_live()==base&&m02_peak()>=base+8192+1024+4);
#ifndef M02_LIBC_ONLY
    p=ns_malloc_n(64,17);assert(p&&m02_live()==base+1088);
    p=ns_realloc_n(p,128,17);assert(p&&m02_live()==base+2176);
    p=ns_realloc_n(p,0,17);assert(!p&&m02_live()==base);
    p=malloc(50);assert(p&&m02_live()==base+50);ns_free(p);
    assert(m02_live()==base);
#endif
    assert(!m02_errors());m02_mark("cleanup",13);
    puts("M02_PROBE_OK");return 0;
}
