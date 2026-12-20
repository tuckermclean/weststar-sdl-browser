/* Checkpoint-only renderer: no allocation interposition, minimal overhead. */
#include <errno.h>
#include <stdio.h>
#include <sys/resource.h>
void m02_mark(const char *name,unsigned next) {
    (void)next;int saved=errno;
    long resident=-1,anon=-1;
    FILE *f=fopen("/proc/self/smaps_rollup","r");
    if(f){char line[256];while(fgets(line,sizeof line,f)){
        if(sscanf(line,"Rss: %ld",&resident)==1)continue;
        if(sscanf(line,"Anonymous: %ld",&anon)==1)continue;
    }fclose(f);}
    struct rusage u={0};getrusage(RUSAGE_SELF,&u);
    fprintf(stderr,"M02_RSS phase=%s rss_kib=%ld anon_kib=%ld hwm_kib=%ld\n",name,resident,anon,u.ru_maxrss);
    fflush(stderr);errno=saved;
}
