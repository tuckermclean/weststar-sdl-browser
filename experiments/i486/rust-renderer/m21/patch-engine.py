from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
a='#include "image.h"';assert s.count(a)==1;s=s.replace(a,a+'\n#include "svg.h"')
a='''    if(!c->fetch(c->ctx,M13_IMAGE,url,&r)||!r.data||!r.width||!r.height||
       r.width>4096||r.height>4096||
       (uint64_t)r.width*r.height*4!=r.len||r.len>IMAGE_CAP||
       r.len>IMAGE_TOTAL-c->bytes)return NULL;
    GBytes *b=g_bytes_new_static(r.data,r.len);
    im->texture=ns_texture_new(r.width,r.height,NS_TEXTURE_BGRA_PREMULTIPLIED,b,r.width*4);
    g_bytes_unref(b);
    if(!im->texture)return NULL;
    im->url=c->entries[i].key;
    im->natural_width=r.width;im->natural_height=r.height;
    im->bytes=r.len;im->loaded=TRUE;c->bytes+=r.len;'''
b='''    if(!c->fetch(c->ctx,M13_IMAGE,url,&r)||!r.data)return NULL;
    int width=r.width,height=r.height;
    size_t pixels=r.len;
    if(!width&&!height){
        /* ABI sentinel: a bounded encoded inert SVG, not a pixel buffer.
         * Never accept an unbounded decoded output into the image cache. */
        if(r.len>256u*1024u||IMAGE_TOTAL-c->bytes<4)return NULL;
        im->texture=ns_svg_decode_bytes(r.data,r.len,&width,&height);
        if(!im->texture){fprintf(stderr,"M21 SVG REJECT decode %s\\n",url);return NULL;}
        pixels=(size_t)width*height*4;
        if(width<1||height<1||width>1024||height>1024||pixels>IMAGE_CAP||pixels>IMAGE_TOTAL-c->bytes){
            ns_texture_unref(im->texture);im->texture=NULL;
            fprintf(stderr,"M21 SVG REJECT cache %s\\n",url);return NULL;
        }
        fprintf(stderr,"M21 SVG IMAGE %s %dx%d bytes=%zu\\n",url,width,height,pixels);
    }else{
        if(!width||!height||width>4096||height>4096||
           (uint64_t)width*height*4!=r.len||r.len>IMAGE_CAP||
           r.len>IMAGE_TOTAL-c->bytes)return NULL;
        GBytes *b=g_bytes_new_static(r.data,r.len);
        im->texture=ns_texture_new(width,height,NS_TEXTURE_BGRA_PREMULTIPLIED,b,width*4);
        g_bytes_unref(b);
        if(!im->texture)return NULL;
    }
    im->url=c->entries[i].key;
    im->natural_width=width;im->natural_height=height;
    im->bytes=pixels;im->loaded=TRUE;c->bytes+=pixels;'''
assert s.count(a)==1;s=s.replace(a,b)
a='    if(!d->root)goto fail;'
b='''    if(!d->root)goto fail;
    if(getenv("M21_LAYOUT_DIAG")){
        unsigned count=0;
        for(const ns_node *n=d->dom;n&&count<24;){
            if(ns_node_is_tag(n,NS_TAG_MAIN)||ns_node_is_tag(n,NS_TAG_H1)||
               ns_node_is_tag(n,NS_TAG_H2)||ns_node_is_tag(n,NS_TAG_HEADER)){
                const ns_style *st=g_hash_table_lookup(d->styles,n);
                const ns_box *box=ns_box_find(d->root,n);
                const char *disp=st?ns_style_keyword(st,NS_CSS_DISPLAY):NULL;
                const char *vis=st?ns_style_keyword(st,NS_CSS_VISIBILITY):NULL;
                const ns_css_value *op=st?ns_style_get(st,NS_CSS_OPACITY):NULL;
                const char *id=ns_element_get_attr(n,"id"),*cl=ns_element_get_attr(n,"class");
                fprintf(stderr,"M21 LAYOUT %s id=%.80s class=%.120s display=%s visibility=%s opacity=%g box=%d x=%.1f y=%.1f w=%.1f h=%.1f\\n",
                       n->name?n->name:"?",id?id:"",cl?cl:"",disp?disp:"?",vis?vis:"?",op&&op->kind==NS_CSS_V_LENGTH?op->u.length.v:1.0,
                       box!=NULL,box?box->x:0,box?box->y:0,box?box->content_width:0,box?box->content_height:0);
                count++;
            }
            if(n->first_child){n=n->first_child;continue;}
            while(n!=d->dom&&!n->next_sibling)n=n->parent;
            if(n==d->dom)break;n=n->next_sibling;
        }
    }'''
assert s.count(a)==1;s=s.replace(a,b);p.write_text(s)
