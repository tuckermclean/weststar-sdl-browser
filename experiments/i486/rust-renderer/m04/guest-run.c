/* Included by guest.py in place of M01's single-render controller.
 * PID 1 streams bytes through a 4 KiB scratch buffer, never retaining a frame.
 */
static long long monotonic_ms(void) {
    struct timespec t;
    if(clock_gettime(CLOCK_MONOTONIC,&t))return -1;
    return (long long)t.tv_sec*1000+t.tv_nsec/1000000;
}
static void run(const char *name,const char *variant,int w,int h) {
    char folder[160],path[200],bin[160],width[16],height[16],length[24],line[8192];
    struct stat st;
    snprintf(folder,sizeof folder,M01_ROOT "/corpus/%s",name);
    snprintf(path,sizeof path,"%s/index.html",folder);
    snprintf(bin,sizeof bin,M01_ROOT "/binaries/%s",variant);
    if(stat(path,&st)||st.st_size<0||st.st_size>262144){printf("M04_INPUT_ERROR %s %s\n",name,variant);return;}
    snprintf(width,sizeof width,"%d",w);snprintf(height,sizeof height,"%d",h);
    snprintf(length,sizeof length,"%ld",(long)st.st_size);
    int input[2],output[2];
    if(pipe(input)||pipe(output)){printf("M04_PIPE_ERROR %s %s\n",name,variant);return;}
    long before=avail();timedout=0;
    printf("M04_START case=%s variant=%s available_kib=%ld\n",name,variant,before);
    pid_t p=fork();
    if(p<0){printf("M04_FORK_ERROR %s %s\n",name,variant);return;}
    if(!p){
        dup2(input[0],0);dup2(output[1],1);
        close(input[0]);close(input[1]);close(output[0]);close(output[1]);
        FILE *f=fopen("/proc/self/oom_score_adj","w");if(f){fputs("0\n",f);fclose(f);}
        if(chdir(folder))_exit(126);
        execl(bin,bin,width,height,"0","-1","-1",length,(char*)0);_exit(127);
    }
    child=p;
    printf("M04_PID pid=%d\n",p);
    close(input[0]);close(output[1]);
    FILE *in=fdopen(input[1],"wb"),*out=fdopen(output[0],"rb");
    unsigned char buf[4096];
    size_t expected=(size_t)w*h*3;
    int css_count=0,doc_height=-1,frames=0,protocol=0;
    const int n=(int)(sizeof scrolls/sizeof scrolls[0]);
    long long session_start=monotonic_ms();
    if(in&&out)for(int frame=0;frame<n;frame++){
        int req=scrolls[frame],actual=-1,dh=-1,used=0;
        long long start=monotonic_ms();
        long avail_before=avail();
        alarm(90);
        if(frame==0){
            if(sendfile_(in,path,0))break;
        }else if(fprintf(in,"SCROLL %d\n",req)<0||fflush(in))break;
        int ready=0;
        for(int i=0;i<33&&fgets(line,sizeof line,out);i++){
            if(!strncmp(line,"CSS ",4)&&frame==0&&css_count<32){
                char sheet[2050],full[2240];
                css_count++;
                if(decode_css(line+4,sheet,sizeof sheet)){
                    if(fputs("-1\n",in)<0||fflush(in))break;
                }else{
                    snprintf(full,sizeof full,"%s/%s",folder,sheet);
                    if(sendfile_(in,full,1))break;
                }
                continue;
            }
            if(sscanf(line,"READY %d %d -%n",&dh,&actual,&used)==2&&used>0&&
               line[used]=='\n'&&!line[used+1]&&dh>=h&&dh<=20000&&
               actual==(req<dh-h?req:dh-h)&&(doc_height<0||doc_height==dh))ready=1;
            break;
        }
        if(!ready)break;
        doc_height=dh;
        uint32_t crc=0xffffffffu;size_t bytes=0;
        while(bytes<expected){
            size_t want=expected-bytes;if(want>sizeof buf)want=sizeof buf;
            size_t got=fread(buf,1,want,out);if(!got)break;
            crc=crc32_(crc,buf,got);bytes+=got;
        }
        if(bytes!=expected)break;
        char idle[64];snprintf(idle,sizeof idle,"IDLE %d %d\n",frame,actual);
        if(!fgets(line,sizeof line,out)||strcmp(line,idle))break;
        long long end=monotonic_ms();alarm(0);
        /* IDLE is emitted only after strip destruction, and the controller
           sends no further command until after the readings. */
        long rss=procfield(p,"smaps_rollup","Rss");
        long anon=procfield(p,"smaps_rollup","Anonymous");
        long hwm=procfield(p,"status","VmHWM");
        long pss=procfield(p,"smaps_rollup","Pss");
        printf("M04_FRAME pid=%d frame=%d requested=%d scroll=%d doc_height=%d bytes=%zu crc32=%08x css=%d elapsed_ms=%lld idle_rss_kib=%ld idle_anon_kib=%ld idle_pss_kib=%ld hwm_kib=%ld available_before_kib=%ld available_idle_kib=%ld\n",
               p,frame,req,actual,dh,bytes,crc^0xffffffffu,css_count,start<0||end<0?-1LL:end-start,
               rss,anon,pss,hwm,avail_before,avail());
        frames++;
    }
    /* No new command follows a failed frame; kill the worker on any truncated
       protocol. End-of-stream and clean wait4 both required on success. */
    alarm(30);
    if(frames==n&&in&&out&&fputs("QUIT\n",in)>=0&&!fflush(in)&&fgetc(out)==EOF&&!ferror(out))protocol=1;
    if(!protocol)kill(p,SIGKILL);
    if(in)fclose(in);else close(input[1]);
    if(out)fclose(out);else close(output[0]);
    struct rusage usage={0};int status=0;pid_t got;
    do{got=wait4(p,&status,0,&usage);}while(got<0&&errno==EINTR);
    alarm(0);child=0;
    int rc=got==p&&WIFEXITED(status)?WEXITSTATUS(status):-1;
    int sig=got==p&&WIFSIGNALED(status)?WTERMSIG(status):0;
    long long end=monotonic_ms();
    printf("M04_RESULT case=%s variant=%s pid=%d protocol=%d frames=%d expected_frames=%d rc=%d signal=%d timeout=%d css=%d peak_rss_kib=%ld elapsed_ms=%lld available_before_kib=%ld available_after_kib=%ld\n",
           name,variant,p,protocol,frames,n,rc,sig,(int)timedout,css_count,usage.ru_maxrss,
           session_start<0||end<0?-1LL:end-session_start,before,avail());
}
