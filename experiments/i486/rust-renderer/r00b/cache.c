/* Host-decoded, bounded raster cache for the R00b experiment.
 * No HTTP, SVG or font decoder is introduced into the i486 worker.
 * The upstream layout and painter remain responsible for all composition. */
#include "image.h"
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
struct ns_image_cache { size_t used; unsigned count; struct { char key[96]; ns_image img; } entries[240]; };
static struct ns_image_cache cache;
ns_image_cache *r00b_cache(void){return &cache;}
void ns_image_cache_begin_generation(ns_image_cache *c){(void)c;}
void ns_image_cache_collect(ns_image_cache *c){(void)c;}
static int allowed(const char *s){
    if(!s||strncmp(s,"asset-",6)||strlen(s)>=90)return 0;
    for(;*s;s++)if(!isalnum((unsigned char)*s)&&*s!='-'&&*s!='.')return 0;
    return 1;
}
ns_image *ns_image_cache_peek(ns_image_cache *c,const char *u){
    if(!c||!allowed(u))return NULL;
    for(unsigned i=0;i<c->count;i++)if(!strcmp(c->entries[i].key,u))return c->entries[i].img.loaded?&c->entries[i].img:NULL;
    if(c->count>=240)return NULL;
    unsigned i=c->count++;
    strcpy(c->entries[i].key,u);ns_image *img=&c->entries[i].img;
    char path[110];snprintf(path,sizeof path,"%s.bgra",u);
    FILE *fp=fopen(path,"rb");uint32_t dims[2];size_t n=0;
    if(!fp)goto miss;
    if(fread(dims,sizeof(uint32_t),2,fp)!=2||!dims[0]||!dims[1]||dims[0]>4096||dims[1]>4096)goto miss;
    n=(size_t)dims[0]*dims[1]*4;
    if(n>4u*1024u*1024u||n>8u*1024u*1024u-c->used)goto miss;
    unsigned char *p=malloc(n);if(!p)goto miss;
    if(fread(p,1,n,fp)!=n||fgetc(fp)!=EOF){free(p);goto miss;}
    fclose(fp);fp=NULL;
    GBytes *bytes=g_bytes_new(p,n);free(p);
    img->texture=ns_texture_new((int)dims[0],(int)dims[1],NS_TEXTURE_BGRA_PREMULTIPLIED,bytes,(gsize)dims[0]*4);
    g_bytes_unref(bytes);
    if(!img->texture)goto miss;
    img->natural_width=(int)dims[0];img->natural_height=(int)dims[1];
    img->loaded=TRUE;img->url=c->entries[i].key;img->bytes=(gint64)n;c->used+=n;
    fprintf(stderr,"R00B_ASSET loaded %s %zu\n",u,n);
    return img;
miss:
    if(fp)fclose(fp);
    fprintf(stderr,"R00B_ASSET missing %s\n",u);return NULL;
}
ns_image *ns_image_cache_insert_encoded(ns_image_cache *c,const char *u,const guchar *d,gsize n){
    (void)c;(void)u;(void)d;(void)n;return NULL;
}
