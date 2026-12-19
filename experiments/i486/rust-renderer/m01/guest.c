/* Linux guest PID 1 / native test controller. No engine modification. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/mount.h>
#include <sys/reboot.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/utsname.h>
#include <sys/wait.h>
#include <unistd.h>

#ifndef M01_ROOT
#define M01_ROOT ""
#endif
static volatile sig_atomic_t child;
static volatile sig_atomic_t timedout;
static void expire(int signum) {
    (void)signum; timedout = 1;
    if (child > 0) kill(child, SIGKILL);
}
static long field(const char *path, const char *key) {
    FILE *f = fopen(path, "r");
    char line[512]; long n=-1;
    if (!f) return -1;
    while (fgets(line,sizeof line,f)) {
        size_t len=strlen(key);
        if (!strncmp(line,key,len) && line[len]==':') {
            if (sscanf(line+len+1,"%ld",&n)!=1) n=-1;
            break;
        }
    }
    fclose(f); return n;
}
static long procfield(pid_t pid,const char *what,const char *key) {
    char path[128]; snprintf(path,sizeof path,"/proc/%d/%s",pid,what);
    return field(path,key);
}
static long avail(void) {return field("/proc/meminfo","MemAvailable");}
static void oom_protect(void) {
    FILE *f=fopen("/proc/self/oom_score_adj","w");
    if(f) {fputs("-1000\n",f);fclose(f);}
}
static int sendfile_(FILE *out, const char *path, int css) {
    FILE *f=fopen(path,"rb"); struct stat st;
    if (!f || fstat(fileno(f),&st) || st.st_size<0 || st.st_size>262144) {
        if(f)fclose(f);
        if(css) return fputs("-1\n",out)<0 || fflush(out);
        return -1;
    }
    if(css && fprintf(out,"%ld\n",(long)st.st_size)<0){fclose(f);return -1;}
    unsigned char buf[4096]; size_t n, total=0;
    while((n=fread(buf,1,sizeof buf,f))>0) {
        if(fwrite(buf,1,n,out)!=n){fclose(f);return -1;}
        total+=n;
    }
    int ok=!ferror(f)&&total==(size_t)st.st_size; fclose(f);
    return !ok || fflush(out);
}
static int decode_css(const char *s,char *out,size_t cap) {
    size_t n=strcspn(s,"\r\n");
    if(n%2 || n/2>=cap)return -1;
    for(size_t i=0;i<n;i+=2){
        char hex[3]={s[i],s[i+1],0}; char *e;
        long c=strtol(hex,&e,16);
        if(*e || c<=0 || c>127 || c=='/' || c=='\\')return -1;
        out[i/2]=(char)c;
    }
    out[n/2]=0;
    if(strncmp(out,"sheet-",6)||strstr(out,".."))return -1;
    return 0;
}
static uint32_t crc32_(uint32_t crc,const unsigned char *p,size_t n){
    static uint32_t table[256]; static int initialized;
    if(!initialized){
        for(unsigned i=0;i<256;i++){uint32_t c=i;for(int j=0;j<8;j++)c=(c>>1)^((c&1)?0xedb88320u:0);table[i]=c;}
        initialized=1;
    }
    while(n--)crc=(crc>>8)^table[(crc^*p++)&255];
    return crc;
}
/* Verify that actual guest RSS and wait4 track a touched 4 MiB allocation. */
static int calibration(void) {
    int request[2],ack[2]; if(pipe(request)||pipe(ack))return 1;
    pid_t p=fork(); if(p<0)return 1;
    if(!p){
        close(request[0]); close(ack[1]);
        size_t n=4*1024*1024;
        volatile unsigned char *buf=mmap(NULL,n,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
        if(buf==MAP_FAILED)_exit(2);
        for(size_t i=0;i<n;i+=4096)buf[i]=17;
        if(write(request[1],"X",1)!=1)_exit(3);
        char b;if(read(ack[0],&b,1)!=1)_exit(4);
        _exit(buf[0]!=17);
    }
    close(request[1]);close(ack[0]);child=p;timedout=0;alarm(30);
    char b;int ready=read(request[0],&b,1)==1;
    long rss=ready?procfield(p,"smaps_rollup","Rss"):-1;
    long anon=ready?procfield(p,"smaps_rollup","Anonymous"):-1;
    (void)write(ack[1],"Y",1);close(request[0]);close(ack[1]);
    int status=0;struct rusage usage={0};
    pid_t got;do{got=wait4(p,&status,0,&usage);}while(got<0&&errno==EINTR);
    alarm(0);child=0;
    /* Linux RSS accounting can be batched. Full smaps is the accurate checkpoint. */
    int ok=ready&&got==p&&WIFEXITED(status)&&WEXITSTATUS(status)==0&&anon>=4096&&rss>=anon&&usage.ru_maxrss>=3584;
    printf("M01_CALIBRATION ok=%d rss_kib=%ld anon_kib=%ld peak_rss_kib=%ld\n",ok,rss,anon,usage.ru_maxrss);
    return !ok;
}
static void run(const char *name,const char *variant,int w,int h) {
    char folder[160], path[200], bin[160], width[16],height[16],length[24],line[8192];
    struct stat st;
    snprintf(folder,sizeof folder,M01_ROOT "/corpus/%s",name);
    snprintf(path,sizeof path,"%s/index.html",folder);
    snprintf(bin,sizeof bin,M01_ROOT "/binaries/%s",variant);
    if(stat(path,&st)||st.st_size<0||st.st_size>262144){printf("M01_INPUT_ERROR %s %s\n",name,variant);return;}
    snprintf(width,sizeof width,"%d",w);snprintf(height,sizeof height,"%d",h);snprintf(length,sizeof length,"%ld",(long)st.st_size);
    int input[2],output[2];
    if(pipe(input)||pipe(output)){printf("M01_PIPE_ERROR %s %s\n",name,variant);return;}
    long before=avail(); timedout=0;
    printf("M01_START %s %s %dx%d available_kib=%ld\n",name,variant,w,h,before);
    pid_t p=fork();
    if(p<0){printf("M01_FORK_ERROR %s %s\n",name,variant);return;}
    if(!p){
        dup2(input[0],0);dup2(output[1],1);
        close(input[0]);close(input[1]);close(output[0]);close(output[1]);
        /* PID 1 must survive OOM; renderer must NOT inherit its protection. */
        FILE *f=fopen("/proc/self/oom_score_adj","w");if(f){fputs("0\n",f);fclose(f);}
        if(chdir(folder))_exit(126);
        execl(bin,bin,width,height,"0","-1","-1",length,(char*)0);_exit(127);
    }
    child=p;alarm(90);
    close(input[0]);close(output[1]);
    FILE *in=fdopen(input[1],"wb"),*out=fdopen(output[0],"rb");
    long rss=-1,anon=-1,pss=-1,private_dirty=-1,vmhwm=-1,vmrss=-1,at_ready=-1;
    uint32_t crc=0xffffffffu; size_t gotbytes=0,expected=(size_t)w*h*3;
    int protocol=0,doc_h=0,css_count=0,scroll=-1; unsigned char buf[4096];
    if(in&&out&&!sendfile_(in,path,0)) {
        for(int i=0;i<33&&fgets(line,sizeof line,out);i++) {
            if(!strncmp(line,"CSS ",4)){
                char sheet[2050],full[2240];css_count++;
                if(decode_css(line+4,sheet,sizeof sheet)) {
                    if(fputs("-1\n",in)<0||fflush(in))break;
                }else{
                    snprintf(full,sizeof full,"%s/%s",folder,sheet);
                    if(sendfile_(in,full,1))break;
                }
                continue;
            }
            if(sscanf(line,"READY %d %d",&doc_h,&scroll)!=2)break;
            /* Worker blocks writing its framebuffer to the pipe while this is sampled. */
            rss=procfield(p,"smaps_rollup","Rss");
            anon=procfield(p,"smaps_rollup","Anonymous");
            pss=procfield(p,"smaps_rollup","Pss");
            private_dirty=procfield(p,"smaps_rollup","Private_Dirty");
            vmhwm=procfield(p,"status","VmHWM");vmrss=procfield(p,"status","VmRSS");
            at_ready=avail();
            while(gotbytes<expected){
                size_t want=expected-gotbytes;if(want>sizeof buf)want=sizeof buf;
                size_t n=fread(buf,1,want,out);if(!n)break;
                crc=crc32_(crc,buf,n);gotbytes+=n;
            }
            if(gotbytes==expected&&fgetc(out)==EOF&&!ferror(out))protocol=1;
            break;
        }
    }
    if(in)fclose(in);else close(input[1]);
    if(out)fclose(out);else close(output[0]);
    if(!protocol)kill(p,SIGKILL);
    struct rusage usage={0};int status=0;pid_t got;
    do{got=wait4(p,&status,0,&usage);}while(got<0&&errno==EINTR);
    alarm(0);child=0;
    int rc=got==p&&WIFEXITED(status)?WEXITSTATUS(status):-1;
    int sig=got==p&&WIFSIGNALED(status)?WTERMSIG(status):0;
    printf("M01_RESULT case=%s variant=%s w=%d h=%d protocol=%d rc=%d signal=%d timeout=%d bytes=%zu crc32=%08x doc_height=%d css=%d peak_rss_kib=%ld ready_rss_kib=%ld ready_anon_kib=%ld ready_pss_kib=%ld ready_private_dirty_kib=%ld ready_vmhwm_kib=%ld ready_vmrss_kib=%ld available_before_kib=%ld available_ready_kib=%ld available_after_kib=%ld\n",
        name,variant,w,h,protocol,rc,sig,(int)timedout,gotbytes,crc^0xffffffffu,doc_h,css_count,usage.ru_maxrss,rss,anon,pss,private_dirty,vmhwm,vmrss,before,at_ready,avail());
}
int main(int argc,char **argv) {
    (void)argc;(void)argv;
    setvbuf(stdout,NULL,_IONBF,0);setvbuf(stderr,NULL,_IONBF,0);
    signal(SIGPIPE,SIG_IGN);
    struct sigaction sa={0};sa.sa_handler=expire;sigaction(SIGALRM,&sa,NULL);
    if(getpid()==1){
        if(mount("proc","/proc","proc",0,NULL)){perror("mount proc");return 1;}
        oom_protect();
    }
    struct utsname u;uname(&u);
    printf("M01_BOOT machine=%s release=%s memtotal_kib=%ld available_kib=%ld swap_kib=%ld\n",u.machine,u.release,field("/proc/meminfo","MemTotal"),avail(),field("/proc/meminfo","SwapTotal"));
    /* Calibrate only the roomy reference guest; lower RAM boots can be too small. */
    if(field("/proc/meminfo","MemTotal")>48000)calibration();
    FILE *jobs=fopen(M01_ROOT "/jobs","r");
    if(!jobs){perror("jobs");return 2;}
    char name[80],variant[80];int w,h;
    while(fscanf(jobs,"%79s %79s %d %d",name,variant,&w,&h)==4) {
        if(w<1||w>800||h<1||h>600||strchr(name,'/')||strchr(variant,'/'))return 3;
        run(name,variant,w,h);
    }
    fclose(jobs);
    puts("M01_DONE");
    if(getpid()==1){sync();reboot(RB_POWER_OFF);for(;;)pause();}
    return 0;
}
