#include "trace.h"
#include <errno.h>
#include <stdio.h>
int main(void)
{
    errno=EDOM;
    m10_mark("probe_first",-1,-1);
    if(errno!=EDOM)return 1;
    m10_mark("probe_second",0,128);
    if(errno!=EDOM)return 2;
    puts("M10_PROBE_OK");
    return 0;
}
