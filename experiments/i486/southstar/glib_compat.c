/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Explicitly tiny GLib ABI subset. No fake no-op event-loop, font, JS,
 * date/time or networking functions: unexpected unresolved symbols fail link.
 * For local UTF-8 HTML/CSS core probe only, not a general GLib replacement. */
#define _GNU_SOURCE
#include <stdlib.h>
#include <stdio.h>
#include <stdint.h>
#include <stddef.h>
#include <stdarg.h>
#include <time.h>
#include <string.h>
#include <errno.h>
#include <iconv.h>

void *g_malloc(size_t n){if(!n)return NULL;void *p=malloc(n);if(!p)abort();return p;}
void *g_malloc0(size_t n){if(!n)return NULL;void *p=calloc(1,n);if(!p)abort();return p;}
void g_free(void *p){free(p);}
int64_t g_get_monotonic_time(void){
    struct timespec t;if(clock_gettime(CLOCK_MONOTONIC,&t))abort();
    return (int64_t)t.tv_sec*1000000+t.tv_nsec/1000;
}
void g_log(const char *domain,int level,const char *format,...){
    va_list ap;fprintf(stderr,"S01_GLIB_LOG[%d]%s ",level,domain?domain:"");va_start(ap,format);
    vfprintf(stderr,format,ap);va_end(ap);fputc('\n',stderr);
}
typedef struct {uint32_t domain;int code;char *message;} GError;
void g_error_free(GError *e){if(e){free(e->message);free(e);}}
/* src and dest encodings are handled by the target libc, not a fake UTF-8
 * decoder. Null return on unsupported conversion, invalid data or overflow. */
char *g_convert(const char *str,ptrdiff_t len,const char *to,const char *from,
                size_t *readp,size_t *writtenp,GError **error){
    if(readp)*readp=0;
    if(writtenp)*writtenp=0;
    if(error)*error=NULL;
    if(!str||!to||!from)return NULL;
    size_t n=len<0?strlen(str):(size_t)len;
    if(n>(SIZE_MAX-8)/4)return NULL;
    iconv_t cd=iconv_open(to,from);if(cd==(iconv_t)-1)return NULL;
    size_t cap=n*4+8,avail=cap-4,rem=n;
    char *result=g_malloc(cap),*out=result,*in=(char *)str;
    size_t rc=iconv(cd,&in,&rem,&out,&avail);
    if(rc!=(size_t)-1)rc=iconv(cd,NULL,NULL,&out,&avail);
    iconv_close(cd);
    if(readp)*readp=n-rem;
    if(rc==(size_t)-1||rem){free(result);return NULL;}
    if(writtenp)*writtenp=(size_t)(out-result);
    memset(out,0,4);return result;
}
