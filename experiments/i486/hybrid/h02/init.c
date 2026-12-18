/* SPDX-License-Identifier: GPL-3.0-or-later */
#define _GNU_SOURCE
#include <sys/mount.h>
#include <sys/wait.h>
#include <sys/resource.h>
#include <sys/reboot.h>
#include <unistd.h>
#include <fcntl.h>
#include <signal.h>
#include <time.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>

static long long now_us(void) {
    struct timespec t;
    if(clock_gettime(CLOCK_MONOTONIC,&t)) return -1;
    return (long long)t.tv_sec*1000000+t.tv_nsec/1000;
}
static long long tvus(struct timeval t) {return (long long)t.tv_sec*1000000+t.tv_usec;}
static void done(int ok) {
    printf("H02_DONE ok=%d\n",ok); fflush(stdout); sync();
    reboot(RB_AUTOBOOT); reboot(RB_POWER_OFF); for(;;) pause();
}
static void check(int ok,const char *why) {
    if(!ok) {printf("H02_INFRA %s errno=%d\n",why,errno); done(0);}
}
static void meminfo(long *total,long *avail,long *swap) {
    FILE *f=fopen("/proc/meminfo","r");check(f!=NULL,"meminfo");
    char l[256];*total=*avail=*swap=-1;long v;
    while(fgets(l,sizeof l,f)){
        if(sscanf(l,"MemTotal: %ld",&v)==1)*total=v;
        else if(sscanf(l,"MemAvailable: %ld",&v)==1)*avail=v;
        else if(sscanf(l,"SwapTotal: %ld",&v)==1)*swap=v;
    }
    fclose(f);check(*total>0&&*avail>=0&&*swap==0,"meminfo/no swap");
}
/* Simultaneous RSS sum, not sum of independent high-water marks.
 * Linux may charge shared pages twice and RSS counters can lag. */
static long rss(pid_t p,int depth) {
    if(depth>4||p<=0)return 0;
    char path[128],l[256];long sum=0,v;
    snprintf(path,sizeof path,"/proc/%d/status",(int)p);
    FILE *f=fopen(path,"r");
    if(!f)return 0;
    while(fgets(l,sizeof l,f))if(sscanf(l,"VmRSS: %ld",&v)==1){sum=v;break;}
    fclose(f);
    snprintf(path,sizeof path,"/proc/%d/task/%d/children",(int)p,(int)p);
    f=fopen(path,"r");
    if(f){int child;while(fscanf(f,"%d",&child)==1)sum+=rss(child,depth+1);fclose(f);}
    return sum;
}
static void run_one(const char *engine,const char *name,int rep) {
    char path[128];snprintf(path,sizeof path,"/fixtures/%s.html",name);
    long total,before,swap;meminfo(&total,&before,&swap);
    printf("H02_BEGIN engine=%s fixture=%s rep=%d available_before_kib=%ld\n",engine,name,rep,before);
    long long start=now_us();check(start>=0,"clock");
    pid_t p=fork();check(p>=0,"fork");
    if(p==0){
        setpgid(0,0);
        setenv("HOME","/tmp",1);setenv("TMPDIR","/tmp",1);setenv("LANG","C",1);
        setenv("STELE_WESTSTAR_WORKER","/weststar-worker",1);
        unsetenv("STELE_WESTSTAR_QEMU");
        execl("/browser","/browser","--h02-fb",path,(char*)NULL);
        perror("exec");_exit(127);
    }
    setpgid(p,p);
    int status=0,timeout=0,samples=0;long high=0,low=before;
    struct rusage r;memset(&r,0,sizeof r);
    for(;;) {
        pid_t got=wait4(p,&status,WNOHANG,&r);
        if(got==p)break;
        check(got==0||(got<0&&errno==EINTR),"wait4");
        long cur=rss(p,0);if(cur>high)high=cur;
        long a;meminfo(&total,&a,&swap);if(a<low)low=a;
        samples++;
        if(now_us()-start>45000000LL){
            timeout=1;kill(-p,SIGKILL);kill(p,SIGKILL);
            do{got=wait4(p,&status,0,&r);}while(got<0&&errno==EINTR);
            check(got==p,"timeout reap");break;
        }
        struct timespec delay={0,10000000L};
        while(nanosleep(&delay,&delay)!=0)check(errno==EINTR,"sampler nanosleep");
    }
    int rc=WIFEXITED(status)?WEXITSTATUS(status):128+(WIFSIGNALED(status)?WTERMSIG(status):0);
    long long wall=now_us()-start;
    // Remove possible orphan after a killed parent (normally worker is reaped).
    kill(-p,SIGKILL);
    while(waitpid(-1,NULL,WNOHANG)>0){}
    long after;meminfo(&total,&after,&swap);if(after<low)low=after;
    printf("H02_RESULT engine=%s fixture=%s rep=%d rc=%d timeout=%d sampled_tree_rss_kib=%ld wait4_maxrss_kib=%ld samples=%d wall_us=%lld user_us=%lld sys_us=%lld available_before_kib=%ld available_min_kib=%ld available_after_kib=%ld\n",
        engine,name,rep,rc,timeout,high,r.ru_maxrss,samples,wall,tvus(r.ru_utime),tvus(r.ru_stime),before,low,after);
}
int main(void) {
    setvbuf(stdout,NULL,_IONBF,0);setvbuf(stderr,NULL,_IONBF,0);
    check(mount("proc","/proc","proc",0,NULL)==0||errno==EBUSY,"mount proc");
    check(mount("sysfs","/sys","sysfs",0,NULL)==0||errno==EBUSY,"mount sys");
    check(mount("tmpfs","/tmp","tmpfs",MS_NOSUID|MS_NODEV,"size=1m")==0,"mount tmp");
    check(access("/proc/1/task/1/children",R_OK)==0,"proc children unavailable");
    FILE *f=fopen("/proc/cmdline","r");check(f!=NULL,"cmdline");
    char cmd[1024];check(fgets(cmd,sizeof cmd,f)!=NULL,"cmdline read");fclose(f);
    const char *engine=strstr(cmd,"h02_engine=hybrid")?"hybrid":"stele";
    check(strstr(cmd,"h02_engine=hybrid")||strstr(cmd,"h02_engine=stele"),"engine arg");
    int fb=open("/dev/fb0",O_RDWR);check(fb>=0,"no framebuffer");close(fb);
    char geometry[128],depth[128];
    f=fopen("/sys/class/graphics/fb0/virtual_size","r");check(f!=NULL,"fb geometry");
    check(fgets(geometry,sizeof geometry,f)!=NULL,"fb geometry read");fclose(f);
    f=fopen("/sys/class/graphics/fb0/bits_per_pixel","r");check(f!=NULL,"fb depth");
    check(fgets(depth,sizeof depth,f)!=NULL,"fb depth read");fclose(f);
    geometry[strcspn(geometry,"\n")]=0;depth[strcspn(depth,"\n")]=0;
    check(atoi(depth)==16,"fb depth is not 16");
    long total,avail,swap;meminfo(&total,&avail,&swap);
    printf("H02_GUEST engine=%s memtotal_kib=%ld available_kib=%ld swap_kib=%ld fb_virtual=%s bpp=%s\n",engine,total,avail,swap,geometry,depth);
    // Failed sleep previously made the sampler spin and biased every timing.
    long long sleep_start=now_us();
    struct timespec test_delay={0,100000000L};
    while(nanosleep(&test_delay,&test_delay)!=0)check(errno==EINTR,"preflight nanosleep");
    check(now_us()-sleep_start>=90000,"preflight sleep duration");
    printf("H02_TIMER_OK elapsed_us=%lld\n",now_us()-sleep_start);
    const char *names[]={"simple","article","stress"};
    for(int rep=1;rep<=3;rep++)for(int i=0;i<3;i++)run_one(engine,names[i],rep);
    done(1);
}
