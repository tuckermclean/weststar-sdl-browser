#include "css.h"
#include <stdio.h>
int main(void){
 const char *values[]={"1294 / 392","calc(1294 / 6 * 6) / calc(392 / 4 * 4)","calc(163 * 4) / calc(95 * 6)","calc(5 / 2)","auto calc(8 / 2) / calc(2)", "calc(10px) / 1"};
 for(unsigned i=0;i<sizeof(values)/sizeof(*values);i++)printf("%s => %d\n",values[i],ns_css_supports_declaration("aspect-ratio",values[i]));
}
