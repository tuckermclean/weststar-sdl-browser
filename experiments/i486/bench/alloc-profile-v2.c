/* SPDX-License-Identifier: GPL-3.0-or-later
 * Diagnostic only: linker-wrapped allocation request counts, not live heap.
 * Return addresses are symbolized against the exact unstripped binary.
 * No malloc in the hot-path counters. Separate executable, not timed variant.
 */
#define _GNU_SOURCE
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <sys/resource.h>
#define SLOTS 2048
typedef struct {uintptr_t pc;uint64_t calls,bytes;} Site;
static Site sites[SLOTS];
static uint64_t counts[4],bytes[3],missed,missed_bytes;
static int paused=1;
static unsigned depth;
static long long last;
void *__real_malloc(size_t);
void *__real_calloc(size_t,size_t);
void *__real_realloc(void *,size_t);
void __real_free(void *);
static void record(unsigned kind,uint64_t n,uintptr_t pc){
    if(paused||depth)return;
    counts[kind]++;if(kind==3)return;bytes[kind]+=n;
    unsigned slot=(unsigned)((pc>>2)^(pc>>12))&(SLOTS-1);
    for(unsigned k=0;k<SLOTS;k++){
        Site *s=&sites[(slot+k)&(SLOTS-1)];
        if(!s->pc||s->pc==pc){s->pc=pc;s->calls++;s->bytes+=n;return;}
    }
    missed++;missed_bytes+=n;
}
#define PC ((uintptr_t)__builtin_return_address(0))
/* Re-entry suppresses libc calloc -> malloc and nscore -> libc duplication.
 * Wrap nscore's public functions too, so the caller is the engine function
 * instead of the generic memory wrapper. Calls bound inside the same object
 * or hidden inside libc may bypass the linker; this is request accounting. */
void *__wrap_malloc(size_t n){record(0,n,PC);depth++;void *p=__real_malloc(n);depth--;return p;}
void *__wrap_calloc(size_t n,size_t m){record(1,(uint64_t)n*m,PC);depth++;void *p=__real_calloc(n,m);depth--;return p;}
void *__wrap_realloc(void *p,size_t n){record(2,n,PC);depth++;void *q=__real_realloc(p,n);depth--;return q;}
void __wrap_free(void *p){record(3,0,PC);depth++;__real_free(p);depth--;}
#define WRAP1(name,kind) void *__real_##name(size_t); void *__wrap_##name(size_t n){record(kind,n,PC);depth++;void *p=__real_##name(n);depth--;return p;}
#define WRAP2(name,kind) void *__real_##name(size_t,size_t); void *__wrap_##name(size_t n,size_t m){record(kind,(uint64_t)n*m,PC);depth++;void *p=__real_##name(n,m);depth--;return p;}
WRAP1(ns_malloc,0)
WRAP1(ns_malloc0,1)
WRAP1(ns_try_malloc,0)
WRAP1(ns_try_malloc0,1)
WRAP2(ns_malloc_n,0)
WRAP2(ns_malloc0_n,1)
WRAP2(ns_try_malloc_n,0)
WRAP2(ns_try_malloc0_n,1)
void *__real_ns_realloc(void *,size_t);
void *__wrap_ns_realloc(void *p,size_t n){record(2,n,PC);depth++;void *q=__real_ns_realloc(p,n);depth--;return q;}
void *__real_ns_realloc_n(void *,size_t,size_t);
void *__wrap_ns_realloc_n(void *p,size_t n,size_t m){record(2,(uint64_t)n*m,PC);depth++;void *q=__real_ns_realloc_n(p,n,m);depth--;return q;}
void __real_ns_free(void *);
void __wrap_ns_free(void *p){record(3,0,PC);depth++;__real_ns_free(p);depth--;}
void w07_phase(const char *name){
    paused=1;struct timespec ts;clock_gettime(CLOCK_MONOTONIC,&ts);
    long long now=(long long)ts.tv_sec*1000000+ts.tv_nsec/1000;
    long rss=-1,hwm=-1,anon=-1,file=-1;FILE *f=fopen("/proc/self/status","r");
    if(f){char line[256];while(fgets(line,sizeof line,f)){
        if(sscanf(line,"VmRSS: %ld",&rss)==1)continue;
        if(sscanf(line,"VmHWM: %ld",&hwm)==1)continue;
        if(sscanf(line,"RssAnon: %ld",&anon)==1)continue;
        if(sscanf(line,"RssFile: %ld",&file)==1)continue;
    }fclose(f);}
    struct rusage u;getrusage(RUSAGE_SELF,&u);
    fprintf(stderr,"W07_PHASE end=%s delta_us=%lld rss_kib=%ld hwm_kib=%ld anon_kib=%ld file_kib=%ld maxrss_kib=%ld malloc_calls=%llu calloc_calls=%llu realloc_calls=%llu free_calls=%llu requested_bytes=%llu unindexed_calls=%llu unindexed_bytes=%llu\n",name,last?now-last:0,rss,hwm,anon,file,u.ru_maxrss,(unsigned long long)counts[0],(unsigned long long)counts[1],(unsigned long long)counts[2],(unsigned long long)counts[3],(unsigned long long)(bytes[0]+bytes[1]+bytes[2]),(unsigned long long)missed,(unsigned long long)missed_bytes);
    /* Separate top sites by requested bytes and call count. No allocation. */
    for(int metric=0;metric<2;metric++){
        unsigned char used[SLOTS]={0};
        for(int rank=0;rank<8;rank++){
            int best=-1;uint64_t score=0;
            for(int i=0;i<SLOTS;i++)if(!used[i]&&sites[i].pc){
                uint64_t v=metric?sites[i].calls:sites[i].bytes;
                if(v>score){best=i;score=v;}
            }
            if(best<0)break;used[best]=1;
            fprintf(stderr,"W07_SITE phase=%s metric=%s pc=%08lx calls=%llu requested_bytes=%llu\n",name,metric?"calls":"bytes",(unsigned long)sites[best].pc,(unsigned long long)sites[best].calls,(unsigned long long)sites[best].bytes);
        }
    }
    memset(sites,0,sizeof sites);memset(counts,0,sizeof counts);memset(bytes,0,sizeof bytes);missed=missed_bytes=0;
    fflush(stderr);clock_gettime(CLOCK_MONOTONIC,&ts);last=(long long)ts.tv_sec*1000000+ts.tv_nsec/1000;paused=0;
}
