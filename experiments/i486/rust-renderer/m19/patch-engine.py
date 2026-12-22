from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
def rep(a,b):
 global s
 assert s.count(a)==1,(s.count(a),a)
 s=s.replace(a,b)
rep('    const char *href=ns_box_hit_link(d->root,x,y+scroll);','''    /* Use the actual DOM target (including atomic images and block boxes)
     * rather than only the text range. Do not click through unrelated layers. */
    const ns_node *target=ns_box_hit_dom(d->root,x,y+scroll);
    const char *href=NULL;
    for(const ns_node *n=target;n;n=n->parent)
        if(ns_node_is_tag(n,NS_TAG_A)){
            href=ns_element_get_attr(n,"href");
            if(href)break;
        }
    if(href&&!*href)href="#";''')
rep('void m13_close(m13_doc *d){','''/* Locate both ordinary boxes and inline atomic boxes in document coordinates. */
static int m19_find_box_y(const ns_box *b,const ns_node *n,double dy,double *out,unsigned depth){
    if(!b||depth>1024)return 0;
    if(b->dom==n){*out=b->y+dy;return 1;}
    dy-=b->scroll_y;
    for(const ns_box *c=b->first_child;c;c=c->next_sibling)
        if(m19_find_box_y(c,n,dy,out,depth+1))return 1;
    for(guint i=0;b->inline_atomics&&i<b->inline_atomics->len;i++){
        const ns_inline_atomic *a=&g_array_index(b->inline_atomics,ns_inline_atomic,i);
        if(a->box&&m19_find_box_y(a->box,n,dy+b->y+a->owner_offset_y-a->box->y,out,depth+1))return 1;
    }
    return 0;
}
int m19_fragment(m13_doc *d,const char *id){
    if(!d||d!=active||!id)return -1;
    if(!*id)return 0;
    const ns_node *named=NULL,*target=NULL;
    for(const ns_node *n=d->dom;n;){
        const char *v=n->kind==NS_NODE_ELEMENT?ns_element_get_attr(n,"id"):NULL;
        if(v&&!strcmp(v,id)){target=n;break;}
        if(!named&&ns_node_is_tag(n,NS_TAG_A)){
            v=ns_element_get_attr(n,"name");
            if(v&&!strcmp(v,id))named=n;
        }
        if(n->first_child){n=n->first_child;continue;}
        while(n!=d->dom&&!n->next_sibling)n=n->parent;
        if(n==d->dom)break;n=n->next_sibling;
    }
    if(!target)target=named;
    if(!target)return !g_ascii_strcasecmp(id,"top")?0:-1;
    double y=0;
    if(!m19_find_box_y(d->root,target,0,&y,0)&&
       !ns_box_inline_rect_for_dom(d->root,target,NULL,&y,NULL,NULL)){
        /* Empty legacy named anchors may have no distinct box; use parent. */
        if(!target->parent||!m19_find_box_y(d->root,target->parent,0,&y,0))return -1;
    }
    return isfinite(y)?clamp_scroll(d,(int)fmax(0,fmin(20000,y))):-1;
}
void m13_close(m13_doc *d){''')
rep('    if(!url||strlen(url)>KEY_CAP||w->slots>=SHEET_CAP||w->attempts>=SHEET_CAP||depth>IMPORT_DEPTH)return;', '''    if(!url)return;
    if(strlen(url)>KEY_CAP||w->slots>=SHEET_CAP||w->attempts>=SHEET_CAP||depth>IMPORT_DEPTH){
        fprintf(stderr,"M19 CSS SKIP limit slots=%u attempts=%u depth=%u url=%.2048s\\n",w->slots,w->attempts,depth,url);return;
    }''')
# fetch_css only, not add_css
a='    if(media&&*media&&!ns_css_media_query_matches(media))return;'
assert s.count(a)==2
s=s.replace(a,'''    if(media&&*media&&!ns_css_media_query_matches(media)){
        fprintf(stderr,"M19 CSS SKIP media=%s url=%s\\n",media,url);return;
    }''',1)
rep('    if(!s)return;\n    ns_css_stylesheet_resolve_urls(s,base);','''    if(!s){fprintf(stderr,"M19 CSS PARSE FAILED %s bytes=%zu\\n",base,len);return;}
    ns_css_stylesheet_resolve_urls(s,base);''')
# C cap only controls individual external sheet. Keep existing memory policy,
# expose opt-in bounded larger individual sheet limit for diagnosis.
rep('#define CSS_CAP (512u*1024u)','#define CSS_CAP (2u*1024u*1024u) /* Rust enforces configured total and per-sheet budget. */')
p.write_text(s)
