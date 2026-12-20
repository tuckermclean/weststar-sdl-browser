#define _GNU_SOURCE
/* Lifetime, pixel and validation checks against the actual i486 gfx object. */
#include "gfx.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/mman.h>
#include <errno.h>
extern gfx_surface_t *m04b_gfx_map_bgra(const char *,int,int);
#define CHECK(c) do { if(!(c)){fprintf(stderr,"M04B_PROBE fail line=%d condition=%s\n",__LINE__,#c);return 1;} }while(0)
int main(void) {
    char path[]="m04b-probe-XXXXXX";
    int fd=mkstemp(path);CHECK(fd>=0);
    uint32_t data[]={2,2,0xff123456,0xff789abc,0x80402010,0xffeeddcc};
    CHECK(write(fd,data,sizeof data)==(ssize_t)sizeof data);
    CHECK(close(fd)==0);
    CHECK(!m04b_gfx_map_bgra(path,1,4)); /* right size, wrong dims */
    CHECK(!m04b_gfx_map_bgra(path,4096,4096)); /* cap */
    gfx_surface_t *s=m04b_gfx_map_bgra(path,2,2);CHECK(s);
    CHECK(gfx_surface_status(s)==GFX_STATUS_SUCCESS);
    CHECK(gfx_image_surface_get_stride(s)==8);
    unsigned char *base=gfx_image_surface_get_data(s)-8;
    CHECK(!memcmp(base+8,data+2,16));
    gfx_surface_t *target=gfx_image_surface_create(GFX_FORMAT_ARGB32,2,2);CHECK(gfx_surface_status(target)==GFX_STATUS_SUCCESS);
    gfx_t *g=gfx_create(target);CHECK(gfx_status(g)==GFX_STATUS_SUCCESS);
    gfx_set_operator(g,GFX_OPERATOR_SOURCE);
    gfx_set_source_surface(g,s,0,0);
    gfx_pattern_set_filter(gfx_get_source(g),GFX_FILTER_NEAREST);
    /* Drop caller's ref and file name; source pattern owns mapping until
       the context's final reference disappears. */
    gfx_surface_destroy(s);CHECK(unlink(path)==0);
    gfx_paint(g);CHECK(gfx_status(g)==GFX_STATUS_SUCCESS);
    CHECK(!memcmp(gfx_image_surface_get_data(target),data+2,16));
    gfx_destroy(g);gfx_surface_destroy(target);
    /* Check last-ref unmapping, not just that map remained valid. Linux
       mincore on the former page must now return ENOMEM. */
    unsigned char vec=0;
    errno=0;CHECK(mincore(base,4096,&vec)==-1&&errno==ENOMEM);
    CHECK(!m04b_gfx_map_bgra(path,2,2));
    puts("M04B_PROBE_OK");
    return 0;
}
