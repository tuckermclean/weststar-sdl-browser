/* Reuse the complete M02 calibration plus pointer lookup/pause checks. */
#define main m02_original_probe
#include "../m02/probe.c"
#undef main
extern void m05_pause(void),m05_resume(void);
extern int m05_lookup(const void *,size_t *,size_t *);
int main(void){
    if(m02_original_probe())return 1;
    uint64_t before=m02_live();
    char *p=malloc(101);size_t req=0,used=0;
    assert(p&&m05_lookup(p,&req,&used)&&req==101&&used>=101);
    assert(!m05_lookup(p+1,&req,&used));
    assert(m02_live()==before+101);
    m05_pause();
    char *q=malloc(211);assert(q&&!m05_lookup(q,&req,&used));
    memset(q,0,211);free(q);
    m05_resume();
    assert(m02_live()==before+101);
    free(p);assert(m02_live()==before&&!m02_errors());
    puts("M05_PROBE_OK");return 0;
}
