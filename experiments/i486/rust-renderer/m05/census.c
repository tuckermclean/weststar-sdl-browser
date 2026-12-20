/* Non-mutating reachable-object census. Only the profiled worker makes
 * allocation claims; ordinary control and checkpoint-only RSS are separate.
 * Claims cover exact tracked allocation bases, not nested opaque objects. */
#include "layout.h"
#include "paint.h"
#include "dom.h"
#include "css.h"
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
/* The same ownership edges used by ns_box_free; no recursion through parent. */
void m05_drop_paint_layouts(ns_box *b){
    if(!b)return;
    GPtrArray *stack=g_ptr_array_new();g_ptr_array_add(stack,b);
    while(stack->len){
        ns_box *cur=g_ptr_array_index(stack,stack->len-1);
        g_ptr_array_set_size(stack,stack->len-1);
        ns_paint_drop_box_cache(cur);
        for(ns_box *x=cur->first_child;x;x=x->next_sibling)g_ptr_array_add(stack,x);
        if(cur->inline_atomics)for(guint i=0;i<cur->inline_atomics->len;i++){
            ns_box *x=g_array_index(cur->inline_atomics,ns_inline_atomic,i).box;
            if(x)g_ptr_array_add(stack,x);
        }
    }
    g_ptr_array_free(stack,TRUE);
}
#ifndef M05_PROFILE
void m05_census(const char *name,const ns_node *doc,ns_box *root,GHashTable *styles)
{(void)name;(void)doc;(void)root;(void)styles;}
#else
extern void m05_pause(void);
extern void m05_resume(void);
extern int m05_lookup(const void *,size_t *,size_t *);
enum { DOM_NODE,DOM_ATTR,DOM_STRING,DOM_EXTRA,DOM_CLASS,DOM_INDEX,
       BOX_SHELL,BOX_TEXT,BOX_ARRAY,BOX_ARRAY_DATA,BOX_LINK_STRING,BOX_MEDIA,
       BOX_MEDIA_STRING,BOX_FRAGMENT,BOX_PAINT_LAYOUT,BOX_SVG_MAP,
       STYLE_MAP,STYLE_SHELL,STYLE_VECTOR,STYLE_VALUE,STYLE_VARS,BUCKETS };
static const char *const names[BUCKETS]={
    "dom_nodes","dom_attrs","dom_strings","dom_extra","dom_class_sets","dom_index_headers",
    "box_shells","box_text","box_array_headers","box_array_data","box_link_strings","box_media",
    "box_media_strings","box_fragment","box_paint_layout_headers","box_svg_map_headers",
    "style_map_header","style_shells","style_vectors","style_value_headers","style_var_headers"
};
typedef struct {size_t requested,usable;unsigned claimed,untracked;} Bucket;
typedef struct {
    GHashTable *claimed,*dom_ref,*style_ref,*box_seen,*dom_seen,*style_seen,*vector_seen;
    Bucket bucket[BUCKETS];
    size_t dom_text_bytes,dom_attr_value_bytes,box_text_bytes,array_logical_bytes;
    unsigned dom_nodes,dom_elements,dom_text_nodes,dom_attrs,dom_extra,dom_class,dom_indexes,
        dom_direct,box_nodes,box_text_nodes,box_links,box_attrs,box_atomics,box_media,paint_layouts,
        map_entries,map_direct,style_nodes,vectors,non_null_value_slots,duplicate_boxes,depth_limit;
} Census;
static GHashTable *set_new(void){return g_hash_table_new(g_direct_hash,g_direct_equal);}
static int add(GHashTable *s,const void *p){
    if(!p||g_hash_table_contains(s,p))return 0;
    g_hash_table_add(s,(gpointer)p);return 1;
}
static void claim(Census *c,unsigned kind,const void *p){
    if(!add(c->claimed,p))return;
    Bucket *b=&c->bucket[kind];size_t req=0,used=0;
    if(m05_lookup(p,&req,&used)){b->claimed++;b->requested+=req;b->usable+=used;}
    else b->untracked++;
}
static void arr(Census *c,GArray *a){
    if(!a)return;
    claim(c,BOX_ARRAY,a);claim(c,BOX_ARRAY_DATA,a->data);
    c->array_logical_bytes+=(size_t)a->len*g_array_get_element_size(a);
}
static void ptrarr(Census *c,GPtrArray *a,int strings){
    if(!a)return;
    claim(c,BOX_ARRAY,a);claim(c,BOX_ARRAY_DATA,a->pdata);
    c->array_logical_bytes+=(size_t)a->len*sizeof(void *);
    if(strings)for(guint i=0;i<a->len;i++)claim(c,BOX_MEDIA_STRING,a->pdata[i]);
}
static void dom(Census *c,const ns_node *n,unsigned depth){
    if(!n)return;
    if(depth>1024){c->depth_limit++;return;}
    if(!add(c->dom_seen,n))return;
    c->dom_nodes++;c->dom_elements+=n->kind==NS_NODE_ELEMENT;c->dom_text_nodes+=n->kind==NS_NODE_TEXT;
    c->dom_direct+=g_hash_table_contains(c->dom_ref,n);
    claim(c,DOM_NODE,n);
    if(n->flags&NS_NODE_OWN_NAME)claim(c,DOM_STRING,n->name);
    if(n->flags&NS_NODE_OWN_TEXT)claim(c,DOM_STRING,n->text);
    if(n->text)c->dom_text_bytes+=(size_t)n->text_len;
    for(const ns_attr *a=n->attrs;a;a=a->next){
        c->dom_attrs++;claim(c,DOM_ATTR,a);
        if(a->flags&NS_ATTR_OWN_NAME)claim(c,DOM_STRING,a->name);
        if(a->flags&NS_ATTR_OWN_VALUE)claim(c,DOM_STRING,a->value);
        /* Namespace strings are separately owned by ns_attr_free. */
        claim(c,DOM_STRING,a->namespace_uri);claim(c,DOM_STRING,a->prefix);claim(c,DOM_STRING,a->local_name);
        if(a->value)c->dom_attr_value_bytes+=a->value_len;
    }
    if(n->class_set){c->dom_class++;claim(c,DOM_CLASS,n->class_set);}
    if(n->extra){
        c->dom_extra++;claim(c,DOM_EXTRA,n->extra);
        GHashTable *idx[]={n->extra->id_index,n->extra->id_counts,n->extra->class_index,n->extra->tag_index};
        for(unsigned i=0;i<sizeof idx/sizeof idx[0];i++)if(idx[i]){c->dom_indexes++;claim(c,DOM_INDEX,idx[i]);}
        claim(c,DOM_STRING,n->extra->public_id);claim(c,DOM_STRING,n->extra->system_id);
        dom(c,ns_node_tpl_content(n),depth+1);
    }
    for(const ns_node *x=n->first_child;x;x=x->next_sibling)dom(c,x,depth+1);
}
/* Exact M03 vector prefix; the lookup never dereferences the reconstructed
 * address. The target vector's reported sizeof independently checks this. */
typedef struct {unsigned refs;ns_css_value *slots[NS_CSS_PROP_COUNT];} M03Vector;
static void style(Census *c,const ns_style *s,unsigned depth){
    if(!s)return;
    if(depth>64){c->depth_limit++;return;}
    if(!add(c->style_seen,s))return;
    c->style_nodes++;claim(c,STYLE_SHELL,s);claim(c,STYLE_VARS,s->vars);
    if(s->values&&add(c->vector_seen,s->values)){
        c->vectors++;
        claim(c,STYLE_VECTOR,(const char *)s->values-offsetof(M03Vector,slots));
        for(unsigned i=0;i<NS_CSS_PROP_COUNT;i++)if(s->values[i]){
            c->non_null_value_slots++;claim(c,STYLE_VALUE,s->values[i]);
        }
    }
    const ns_style *pseudo[]={s->before,s->after,s->first_letter,s->first_line,s->placeholder,s->selection,
        s->marker,s->backdrop,s->file_selector_button,s->progress_value};
    for(unsigned i=0;i<sizeof pseudo/sizeof pseudo[0];i++)style(c,pseudo[i],depth+1);
}
static void style_ref(Census *c,const ns_style *s){if(s)add(c->style_ref,s);}
static void node_ref(Census *c,const ns_node *n){if(n)add(c->dom_ref,n);}
static void box(Census *c,ns_box *b,unsigned depth){
    if(!b)return;
    if(depth>1024){c->depth_limit++;return;}
    if(!add(c->box_seen,b)){c->duplicate_boxes++;return;}
    c->box_nodes++;c->box_text_nodes+=b->kind==NS_BOX_TEXT;
    claim(c,BOX_SHELL,b);
    node_ref(c,b->dom);style_ref(c,b->style);
    if(b->text){c->box_text_bytes+=strlen(b->text)+1;claim(c,BOX_TEXT,b->text);}
    if(b->paint_layout){c->paint_layouts++;claim(c,BOX_PAINT_LAYOUT,b->paint_layout);}
    arr(c,b->links);arr(c,b->attrs);arr(c,b->inline_atomics);
    arr(c,b->table_col_hints);arr(c,b->grid_col_tracks);arr(c,b->grid_row_tracks);
    if(b->links)for(guint i=0;i<b->links->len;i++){
        ns_link_range *l=&g_array_index(b->links,ns_link_range,i);c->box_links++;
        node_ref(c,l->dom);claim(c,BOX_LINK_STRING,l->href);claim(c,BOX_LINK_STRING,l->target);
    }
    if(b->attrs)for(guint i=0;i<b->attrs->len;i++){
        ns_inline_attr *a=&g_array_index(b->attrs,ns_inline_attr,i);c->box_attrs++;
        node_ref(c,a->dom);style_ref(c,a->style);
    }
    if(b->inline_atomics)for(guint i=0;i<b->inline_atomics->len;i++){
        c->box_atomics++;box(c,g_array_index(b->inline_atomics,ns_inline_atomic,i).box,depth+1);
    }
    if(b->media){
        c->box_media++;claim(c,BOX_MEDIA,b->media);
        ns_box_media *m=b->media;
        const char *ss[]={m->image_src,m->bg_image_src,m->marker_image_src,m->border_image_src,m->video_src,m->video_poster,m->video_audio_src};
        for(unsigned i=0;i<sizeof ss/sizeof ss[0];i++)claim(c,BOX_MEDIA_STRING,ss[i]);
        ptrarr(c,m->bg_layer_srcs,1);ptrarr(c,m->bg_layer_images,0);
    }
    if(b->fragment_context){claim(c,BOX_FRAGMENT,b->fragment_context);arr(c,b->fragment_context->fragmentainers);}
    if(b->svg_styles){
        GHashTableIter it;gpointer key,value;claim(c,BOX_SVG_MAP,b->svg_styles);
        g_hash_table_iter_init(&it,b->svg_styles);
        while(g_hash_table_iter_next(&it,&key,&value)){node_ref(c,key);style_ref(c,value);style(c,value,0);}
    }
    for(ns_box *x=b->first_child;x;x=x->next_sibling)box(c,x,depth+1);
}
void m05_census(const char *name,const ns_node *doc,ns_box *root,GHashTable *styles){
    m05_pause();
    Census c={0};
    c.claimed=set_new();c.dom_ref=set_new();c.style_ref=set_new();c.box_seen=set_new();c.dom_seen=set_new();c.style_seen=set_new();c.vector_seen=set_new();
    box(&c,root,0);dom(&c,doc,0);
    claim(&c,STYLE_MAP,styles);
    GHashTableIter it;gpointer key,value;
    if(styles){
        g_hash_table_iter_init(&it,styles);
        while(g_hash_table_iter_next(&it,&key,&value)){
            c.map_entries++;c.map_direct+=g_hash_table_contains(c.style_ref,value);style(&c,value,0);
        }
    }
    /* Non-owning style references are counted by identity, not traversed. */
    fprintf(stderr,"M05_CENSUS point=%s dom_nodes=%u dom_elements=%u dom_text_nodes=%u dom_attrs=%u dom_extra=%u dom_class=%u dom_indexes=%u dom_direct=%u dom_text_bytes=%zu dom_attr_value_bytes=%zu boxes=%u text_boxes=%u inline_attrs=%u links=%u atomics=%u media=%u paint_layouts=%u box_text_bytes=%zu array_logical_bytes=%zu style_map_entries=%u style_map_direct=%u direct_style_refs=%u style_shells=%u vectors=%u value_slots=%u duplicate_boxes=%u depth_limit=%u node_size=%zu attr_size=%zu box_size=%zu inline_attr_size=%zu style_size=%zu vector_size=%zu\n",
        name,c.dom_nodes,c.dom_elements,c.dom_text_nodes,c.dom_attrs,c.dom_extra,c.dom_class,c.dom_indexes,c.dom_direct,
        c.dom_text_bytes,c.dom_attr_value_bytes,c.box_nodes,c.box_text_nodes,c.box_attrs,c.box_links,c.box_atomics,c.box_media,
        c.paint_layouts,c.box_text_bytes,c.array_logical_bytes,c.map_entries,c.map_direct,g_hash_table_size(c.style_ref),c.style_nodes,c.vectors,c.non_null_value_slots,
        c.duplicate_boxes,c.depth_limit,sizeof(ns_node),sizeof(ns_attr),sizeof(ns_box),sizeof(ns_inline_attr),sizeof(ns_style),sizeof(M03Vector));
    for(unsigned i=0;i<BUCKETS;i++)fprintf(stderr,"M05_BUCKET point=%s kind=%s requested=%zu usable=%zu tracked=%u untracked=%u\n",
        name,names[i],c.bucket[i].requested,c.bucket[i].usable,c.bucket[i].claimed,c.bucket[i].untracked);
    GHashTable *sets[]={c.claimed,c.dom_ref,c.style_ref,c.box_seen,c.dom_seen,c.style_seen,c.vector_seen};
    for(unsigned i=0;i<sizeof sets/sizeof sets[0];i++)g_hash_table_destroy(sets[i]);
    fflush(stderr);m05_resume();
}
#endif
