from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
def rep(a,b):
 global s
 assert s.count(a)==1,(a[:120],s.count(a))
 s=s.replace(a,b)
rep('m13_doc *m13_open(const uint8_t *html', '''/* The upstream CSS evaluator requires actual container dimensions from the
 * previous layout. Collect only principal boxes, not pseudos sharing a DOM
 * node or anonymous inline runs. Never keep box/style pointers in the map. */
static void m22_container_boxes(const ns_box *b,GHashTable *styles,GHashTable *map,unsigned depth){
    if(!b||depth>512)return;
    if(b->dom&&b->style&&b->style==g_hash_table_lookup(styles,b->dom)){
        const char *type=ns_style_keyword(b->style,NS_CSS_CONTAINER_TYPE);
        if(type&&(!strcmp(type,"inline-size")||!strcmp(type,"size"))&&
           isfinite(b->content_width)&&isfinite(b->content_height)){
            const char *name=ns_style_keyword(b->style,NS_CSS_CONTAINER_NAME);
            const char *wm=ns_style_keyword(b->style,NS_CSS_WRITING_MODE);
            ns_css_container_map_add(map,b->dom,type,name,b->content_width,b->content_height,
                wm&&(!strncmp(wm,"vertical",8)||!strncmp(wm,"sideways",8)));
        }
    }
    for(const ns_box *c=b->first_child;c;c=c->next_sibling)
        m22_container_boxes(c,styles,map,depth+1);
    for(guint i=0;b->inline_atomics&&i<b->inline_atomics->len;i++)
        m22_container_boxes(g_array_index(b->inline_atomics,ns_inline_atomic,i).box,styles,map,depth+1);
}
/* The static document cannot mutate. Usually one layout suffices; pages with
 * size queries need a bounded re-cascade after actual geometry is available.
 * Release the previous tree before rebuilding to avoid two resident layouts. */
static void m22_cascade_layout(m13_doc *d,GPtrArray *sheets,int w){
    gboolean candidate=FALSE;
    for(guint i=0;i<sheets->len;i++)
        if(ns_css_stylesheet_has_container_rules(g_ptr_array_index(sheets,i)))candidate=TRUE;
    GHashTable *last=NULL;
    unsigned passes=0;
    gboolean converged=TRUE;
    ns_css_set_container_map(NULL);
    for(unsigned i=0;i<3;i++){
        ns_css_container_features_begin();
        d->styles=ns_css_compute_scoped(d->dom,(const ns_css_stylesheet *const*)sheets->pdata,NULL,sheets->len);
        if(!d->styles)break;
        d->root=ns_layout_build(d->dom,d->styles,w,NULL,0,0,&d->cache,NULL);
        passes++;
        if(!d->root||getenv("M22_NO_CQ")||(!candidate&&!ns_css_container_units_seen()))break;
        GHashTable *next=ns_css_container_map_new();
        m22_container_boxes(d->root,d->styles,next,0);
        unsigned count=g_hash_table_size(next);
        gboolean same=ns_css_container_maps_equal(last,next);
        fprintf(stderr,"M22 CQ pass=%u containers=%u stable=%d\\n",passes,count,same);
        if(same||i==2){
            converged=same;
            g_hash_table_destroy(next);
            break;
        }
        ns_css_set_container_map(NULL);
        if(last)g_hash_table_destroy(last);
        last=next;
        ns_css_set_container_map(last);
        ns_box_free(d->root);d->root=NULL;
        g_hash_table_destroy(d->styles);d->styles=NULL;
    }
    ns_css_set_container_map(NULL);
    if(last)g_hash_table_destroy(last);
    fprintf(stderr,"M22 CASCADE_LAYOUT passes=%u converged=%d\\n",passes,converged);
}
m13_doc *m13_open(const uint8_t *html''')
rep('''    d->styles=ns_css_compute_scoped(d->dom,(const ns_css_stylesheet *const*)sheets->pdata,NULL,sheets->len);
    ns_css_relayout_leave();''','''    m22_cascade_layout(d,sheets,w);
    ns_css_relayout_leave();''')
rep('''    if(!d->styles)goto fail;
    d->root=ns_layout_build(d->dom,d->styles,w,NULL,0,0,&d->cache,NULL);
    if(!d->root)goto fail;''','''    if(!d->styles||!d->root)goto fail;''')
p.write_text(s)
