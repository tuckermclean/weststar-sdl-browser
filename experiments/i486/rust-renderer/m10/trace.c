/* Deliberately separate from allocator hooks: bounded stack records, direct
 * stderr writes, no file streams, no retained samples, no heap allocation. */
#include "trace.h"
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <sys/resource.h>
#include <time.h>

static unsigned seq;

static void sendline(const char *line, size_t len)
{
    while (len) {
        ssize_t n=write(STDERR_FILENO,line,len);
        if(n<0 && errno==EINTR)continue;
        if(n<=0)return;
        line+=n;len-=(size_t)n;
    }
}

#ifndef M10_MARK_ONLY
static void proc_read(const char *path,char *buf,size_t cap)
{
    buf[0]=0;
    int fd=open(path,O_RDONLY);
    if(fd<0)return;
    ssize_t n;
    do {n=read(fd,buf,cap-1);} while(n<0&&errno==EINTR);
    if(n>0)buf[n]=0;
    close(fd);
}

static long field(const char *buf,const char *key)
{
    size_t k=strlen(key);
    for(const char *p=buf;*p;){
        if(!strncmp(p,key,k)&&p[k]==':'){
            p+=k+1;
            while(*p==' '||*p=='\t')++p;
            if(*p<'0'||*p>'9')return -1;
            long n=0;
            while(*p>='0'&&*p<='9')n=n*10+(*p++-'0');
            return n;
        }
        p=strchr(p,'\n');
        if(!p)break;
        ++p;
    }
    return -1;
}

static long long tv_ms(struct timeval t)
{
    return (long long)t.tv_sec*1000+t.tv_usec/1000;
}

static void sample(unsigned id,const char *phase,int frame,int band)
{
    struct rusage u;
    int ok=getrusage(RUSAGE_SELF,&u)==0;
    struct timespec t;
    long long ms=clock_gettime(CLOCK_MONOTONIC,&t)==0?
        (long long)t.tv_sec*1000+t.tv_nsec/1000000:-1;
    char proc[2048],line[384];
    proc_read("/proc/self/status",proc,sizeof proc);
    long rss=field(proc,"VmRSS"),anon=field(proc,"RssAnon"),file=field(proc,"RssFile");
    proc_read("/proc/meminfo",proc,sizeof proc);
    long avail=field(proc,"MemAvailable");
    int n=snprintf(line,sizeof line,
        "M10_SAMPLE seq=%u phase=%s frame=%d band=%d pid=%ld ms=%lld rss_kib=%ld anon_kib=%ld file_kib=%ld available_kib=%ld hwm_kib=%ld minor_faults=%ld major_faults=%ld user_ms=%lld sys_ms=%lld\n",
        id,phase,frame,band,(long)getpid(),ms,rss,anon,file,avail,
        ok?u.ru_maxrss:-1L,ok?u.ru_minflt:-1L,ok?u.ru_majflt:-1L,
        ok?tv_ms(u.ru_utime):-1LL,ok?tv_ms(u.ru_stime):-1LL);
    if(n>0&&(size_t)n<sizeof line)sendline(line,(size_t)n);
}
#endif

void m10_mark(const char *phase,int frame,int band)
{
    int saved=errno;
    unsigned id=++seq;
    char line[160];
    /* Write the entry before sampling: a missing sample identifies stalls
     * inside the observer, rather than falsely blaming the next operation. */
    int n=snprintf(line,sizeof line,"M10_ENTER seq=%u phase=%s frame=%d band=%d pid=%ld\n",
        id,phase,frame,band,(long)getpid());
    if(n>0&&(size_t)n<sizeof line) sendline(line,(size_t)n);
#ifndef M10_MARK_ONLY
    sample(id,phase,frame,band);
#endif
    errno=saved;
}
