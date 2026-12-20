"""Add VM pressure diagnostics to the exact M04 guest protocol/watchdog."""
from pathlib import Path
import sys
src,dst=sys.argv[1:3]
s=Path(src).read_text()
def rep(a,b):
    global s
    if s.count(a)!=1:raise ValueError(a)
    s=s.replace(a,b)
rep('static void run(const char *name,const char *variant,int w,int h) {','''/* Global reclaim counters and per-process faults, sampled only at IDLE
 * (never inside a paint) and at session boundaries. */
static void vm_snapshot(const char *phase,int frame,pid_t pid) {
    long long maj=-1,scan=-1,steal=-1,stall=-1;
    FILE *v=fopen("/proc/vmstat","r");
    if(v){
        char key[96];long long n;
        while(fscanf(v,"%95s %lld",key,&n)==2){
            if(!strcmp(key,"pgmajfault"))maj=n;
            else if(!strcmp(key,"pgscan_direct"))scan=n;
            else if(!strcmp(key,"pgsteal_direct"))steal=n;
            else if(!strncmp(key,"allocstall",10))stall=(stall<0?0:stall)+n;
        }
        fclose(v);
    }else stall=-1;
    long long minflt=-1,majflt=-1,utime=-1,stime=-1;
    if(pid>0){
        char path[64],line[512];snprintf(path,sizeof path,"/proc/%d/stat",pid);
        FILE *f=fopen(path,"r");
        if(f){
            if(fgets(line,sizeof line,f)){
                char *tail=strrchr(line,')'),*save=NULL;
                if(tail){
                    int fieldno=3;
                    for(char *tok=strtok_r(tail+1," ",&save);tok;tok=strtok_r(NULL," ",&save),fieldno++){
                        if(fieldno==10)minflt=strtoll(tok,NULL,10);
                        if(fieldno==12)majflt=strtoll(tok,NULL,10);
                        if(fieldno==14)utime=strtoll(tok,NULL,10);
                        if(fieldno==15){stime=strtoll(tok,NULL,10);break;}
                    }
                }
            }
            fclose(f);
        }
    }
    printf("M04B_VM phase=%s frame=%d pid=%d minor_faults=%lld major_faults=%lld user_ticks=%lld sys_ticks=%lld global_major_faults=%lld pgscan_direct=%lld pgsteal_direct=%lld allocstall=%lld\\n",
        phase,frame,pid,minflt,majflt,utime,stime,maj,scan,steal,stall);
}
static void run(const char *name,const char *variant,int w,int h) {''')
rep('    pid_t p=fork();\n    if(p<0){printf("M04_FORK_ERROR','    vm_snapshot("start",-1,0);\n    pid_t p=fork();\n    if(p<0){printf("M04_FORK_ERROR')
rep('        frames++;','        vm_snapshot("idle",frame,p);\n        frames++;')
rep('    printf("M04_RESULT case=','''    vm_snapshot("finish",frames,0);
    printf("M04B_WAIT minor_faults=%ld major_faults=%ld user_ms=%lld sys_ms=%lld\\n",
        usage.ru_minflt,usage.ru_majflt,
        (long long)usage.ru_utime.tv_sec*1000+usage.ru_utime.tv_usec/1000,
        (long long)usage.ru_stime.tv_sec*1000+usage.ru_stime.tv_usec/1000);
    printf("M04_RESULT case=''')
Path(dst).write_text(s)
