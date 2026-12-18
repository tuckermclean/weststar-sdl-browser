/* SPDX-License-Identifier: GPL-3.0-or-later
 * W07: minimal PID 1 under the released Monolith kernel.
 * All measured processes execute natively in the 32-bit guest, not qemu-user.
 */
#define _GNU_SOURCE
#include <sys/mount.h>
#include <sys/wait.h>
#include <sys/resource.h>
#include <sys/reboot.h>
#include <sys/stat.h>
#include <unistd.h>
#include <signal.h>
#include <time.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <errno.h>
static volatile sig_atomic_t child_pid;
static int cache_off;
static void timed_out(int sig){(void)sig;if(child_pid>0)kill(child_pid,SIGKILL);}
static long long us(struct timespec t){return (long long)t.tv_sec*1000000+t.tv_nsec/1000;}
static long long tvus(struct timeval t){return (long long)t.tv_sec*1000000+t.tv_usec;}
static void done(int ok){printf("BENCH_DONE ok=%d\n",ok);fflush(stdout);sync();reboot(RB_AUTOBOOT);reboot(RB_POWER_OFF);for(;;)pause();}
static void check(int ok,const char *why){if(!ok){printf("BENCH_ERROR %s errno=%d\n",why,errno);done(0);}}
static void meminfo(long *total,long *free_kb,long *avail,long *swap){
    FILE *f=fopen("/proc/meminfo","r");check(f!=NULL,"meminfo");
    char line[256];*total=*free_kb=*avail=*swap=-1;
    while(fgets(line,sizeof line,f)){
        long v;
        if(sscanf(line,"MemTotal: %ld",&v)==1)*total=v;
        else if(sscanf(line,"MemFree: %ld",&v)==1)*free_kb=v;
        else if(sscanf(line,"MemAvailable: %ld",&v)==1)*avail=v;
        else if(sscanf(line,"SwapTotal: %ld",&v)==1)*swap=v;
    }
    fclose(f);check(*total>0&&*swap>=0,"meminfo fields");
}
static int inspect_output(const char *path,int west,uint32_t *hash,long *bytes){
    FILE *f=fopen(path,"rb");if(!f)return 0;
    unsigned char h[24];size_t n=fread(h,1,sizeof h,f);int good=0;
    if(west){rewind(f);int w=0,hg=0,m=0;good=fscanf(f,"P6 %d %d %d",&w,&hg,&m)==3&&w==800&&hg==480&&m==255;}
    else if(n==24&&!memcmp(h,"\x89PNG\r\n\x1a\n",8)&&!memcmp(h+12,"IHDR",4)){
        uint32_t w=(uint32_t)h[16]<<24|(uint32_t)h[17]<<16|(uint32_t)h[18]<<8|h[19];
        uint32_t hg=(uint32_t)h[20]<<24|(uint32_t)h[21]<<16|(uint32_t)h[22]<<8|h[23];
        good=w==800&&hg==480;
    }
    rewind(f);unsigned char buf[4096];*hash=2166136261u;*bytes=0;
    while((n=fread(buf,1,sizeof buf,f))){*bytes+=(long)n;for(size_t i=0;i<n;i++){*hash^=buf[i];*hash*=16777619u;}}
    if(ferror(f))good=0;fclose(f);
    if(west&&*bytes<800L*480*3)good=0;
    return good;
}
static void run_one(int west,const char *name,int rep){
    char input[128];snprintf(input,sizeof input,"/fixtures/%s.html",name);
    const char *output=west?"/tmp/output.ppm":"/tmp/output.png";unlink(output);
    long total,fr,avail,swap;meminfo(&total,&fr,&avail,&swap);
    struct timespec t0,t1;check(clock_gettime(CLOCK_MONOTONIC,&t0)==0,"clock start");
    pid_t pid=fork();check(pid>=0,"fork");
    if(pid==0){
        setenv("HOME","/tmp",1);setenv("TMPDIR","/tmp",1);setenv("LANG","C",1);
        if(cache_off)setenv("NS_LAYOUT_CACHE","0",1);
        if(west){char *const args[]={"/weststar",(char*)input,(char*)output,"800","480",NULL};execv(args[0],args);}
        else{char *const args[]={"/stele","--headless","--dump-png",(char*)input,(char*)output,"--viewport-height","480",NULL};execv(args[0],args);}
        perror("exec");_exit(127);
    }
    child_pid=pid;alarm(45);int status=0;struct rusage r;memset(&r,0,sizeof r);pid_t got;
    do{got=wait4(pid,&status,0,&r);}while(got<0&&errno==EINTR);
    alarm(0);child_pid=0;check(got==pid,"wait4");check(clock_gettime(CLOCK_MONOTONIC,&t1)==0,"clock end");
    int rc=WIFEXITED(status)?WEXITSTATUS(status):128+(WIFSIGNALED(status)?WTERMSIG(status):0);
    uint32_t hash=0;long bytes=0;int valid=rc==0&&inspect_output(output,west,&hash,&bytes);
    long total2,fr2,avail2,swap2;meminfo(&total2,&fr2,&avail2,&swap2);
    printf("BENCH_RESULT engine=%s fixture=%s rep=%d rc=%d valid=%d rss_kib=%ld elapsed_us=%lld user_us=%lld sys_us=%lld available_before_kib=%ld available_after_kib=%ld output_bytes=%ld fnv32=%08x\n",west?"weststar":"stele",name,rep,rc,valid,r.ru_maxrss,us(t1)-us(t0),tvus(r.ru_utime),tvus(r.ru_stime),avail,avail2,bytes,hash);
    fflush(stdout);unlink(output);
}
int main(void){
    setvbuf(stdout,NULL,_IONBF,0);setvbuf(stderr,NULL,_IONBF,0);
    check(mount("proc","/proc","proc",0,NULL)==0||errno==EBUSY,"mount proc");
    check(mount("tmpfs","/tmp","tmpfs",MS_NOSUID|MS_NODEV,"size=3m")==0,"mount tmpfs");
    FILE *f=fopen("/proc/cmdline","r");check(f!=NULL,"cmdline");char cmd[1024];check(fgets(cmd,sizeof cmd,f)!=NULL,"cmdline read");fclose(f);
    int west=strstr(cmd,"bench_engine=weststar")!=NULL;check(west||strstr(cmd,"bench_engine=stele")!=NULL,"engine selection");
    cache_off=strstr(cmd,"bench_cache=off")!=NULL;
    long total,fr,avail,swap;meminfo(&total,&fr,&avail,&swap);
    printf("BENCH_GUEST engine=%s memtotal_kib=%ld memfree_kib=%ld available_kib=%ld swap_kib=%ld\n",west?"weststar":"stele",total,fr,avail,swap);
    check(swap==0,"swap must be disabled");
    struct sigaction sa={0};sa.sa_handler=timed_out;sigemptyset(&sa.sa_mask);check(sigaction(SIGALRM,&sa,NULL)==0,"alarm");
    const char *names[]={"w06","article","stress"};
    for(int rep=1;rep<=3;rep++)for(int i=0;i<3;i++)run_one(west,names[i],rep);
    done(1);
}
