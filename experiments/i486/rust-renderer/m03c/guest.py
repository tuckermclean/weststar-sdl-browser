"""Add monotonic per-child elapsed time to the unchanged guest protocol."""
from pathlib import Path
import sys
src,dest=sys.argv[1:3]
s=Path(src).read_text()
def replace(a,b):
    global s
    assert s.count(a)==1, a
    s=s.replace(a,b)
replace('#include <unistd.h>','#include <unistd.h>\n#include <time.h>')
replace('    long before=avail(); timedout=0;',
        '    long before=avail(); timedout=0;\n    struct timespec start={0},end={0};\n    int timer_ok=clock_gettime(CLOCK_MONOTONIC,&start)==0;')
replace('    alarm(0);child=0;\n    int rc=',
        '    alarm(0);child=0;\n    timer_ok=clock_gettime(CLOCK_MONOTONIC,&end)==0 && timer_ok;\n    long long ms=(long long)(end.tv_sec-start.tv_sec)*1000+(end.tv_nsec-start.tv_nsec)/1000000;\n    printf("M03C_TIME elapsed_ms=%lld\\n",timer_ok?ms:-1LL);\n    int rc=')
Path(dest).write_text(s)
