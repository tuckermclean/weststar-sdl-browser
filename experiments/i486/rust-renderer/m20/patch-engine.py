from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
def rep(a,b):
 global s
 assert s.count(a)==1,(s.count(a),a)
 s=s.replace(a,b)
rep('#define HTML_CAP (1024u*1024u)','#define HTML_CAP (8u*1024u*1024u) /* Explicit bounded Rust document budget. */')
rep('#define SHEET_CAP 32','#define SHEET_CAP 64')
rep('    unsigned slots, attempts;','''    unsigned slots, attempts;
    unsigned cached_count;
    struct { char *url,*layer; ns_css_stylesheet *sheet; } cached[SHEET_CAP];
    GHashTable *classes,*ids;
    unsigned rules_in,rules_retained,reused;
''')
rep('static void add_css(struct sheet_walk *,const char *,size_t,const char *,const char *,const char *,unsigned);','''/* A positive class or ID in a selector compound is a necessary condition.
 * Do not infer anything from :is/:not/:has, attribute tests, dynamic pseudo
 * states, type selectors, or container queries. Keep the entire rule if any
 * selector could match. No script mutates this document before next open. */
static gboolean m20_collect_names(struct sheet_walk *w,const ns_node *root,unsigned depth){
    if(!root||depth>64)return FALSE;
    for(const ns_node *n=root;n;){
        if(n->flags&(NS_NODE_XML_DOC|NS_NODE_QUIRKS))return FALSE;
        if(n->kind==NS_NODE_ELEMENT){
            const char *id=ns_element_get_attr(n,"id");
            if(id)g_hash_table_add(w->ids,g_strdup(id));
            guint count=0;const ns_class_token *tokens=ns_node_class_tokens(n,&count);
            for(guint i=0;i<count;i++)
                g_hash_table_add(w->classes,g_strndup(tokens[i].p,tokens[i].len));
        }
        // Include inert template content too: over-inclusion is safe.
        if(n->extra&&n->extra->tpl_content&&
           !m20_collect_names(w,n->extra->tpl_content,depth+1))return FALSE;
        if(n->first_child){n=n->first_child;continue;}
        while(n!=root&&!n->next_sibling)n=n->parent;
        if(n==root)break;n=n->next_sibling;
    }
    return TRUE;
}
static gboolean m20_names(struct sheet_walk *w){
    w->classes=g_hash_table_new_full(g_str_hash,g_str_equal,g_free,NULL);
    w->ids=g_hash_table_new_full(g_str_hash,g_str_equal,g_free,NULL);
    if(m20_collect_names(w,w->doc->dom,0))return TRUE;
    g_hash_table_destroy(w->classes);g_hash_table_destroy(w->ids);
    w->classes=NULL;w->ids=NULL;return FALSE;
}
static gboolean m20_possible(const struct sheet_walk *w,const ns_css_selector *sel){
    if(!sel||!sel->compounds)return TRUE;
    for(guint i=0;i<sel->compounds->len;i++){
        const ns_css_simple *simple=g_ptr_array_index(sel->compounds,i);
        if(!simple)continue;
        if(simple->id&&!g_hash_table_contains(w->ids,simple->id))return FALSE;
        for(guint j=0;simple->classes&&j<simple->classes->len;j++)
            if(!g_hash_table_contains(w->classes,g_ptr_array_index(simple->classes,j)))return FALSE;
    }
    return TRUE;
}
static void m20_prune(struct sheet_walk *w,ns_css_stylesheet *s){
    if(!s||!s->rules)return;
    guint before=s->rules->len;
    w->rules_in+=before;
    if(w->classes&&w->ids){
        /* Stable compaction; free removed rules via the array's registered
         * destructor, preserving order of surviving rules. Reverse removal
         * avoids shifting long tails when the majority are impossible. */
        for(guint i=before;i>0;i--){
            ns_css_rule *r=g_ptr_array_index(s->rules,i-1);
            if(!r||!r->selectors||!r->selectors->len)continue;
            gboolean possible=FALSE;
            for(guint j=0;j<r->selectors->len;j++)
                if(m20_possible(w,g_ptr_array_index(r->selectors,j))){possible=TRUE;break;}
            if(!possible)g_ptr_array_remove_index(s->rules,i-1);
        }
    }
    w->rules_retained+=s->rules->len;
}
static void add_css(struct sheet_walk *,const char *,size_t,const char *,const char *,const char *,unsigned);''')
rep('    w->attempts++;\n    m13_resource r={0};','''    /* Identical non-importing stylesheet references are the same immutable
     * sheet, but retain a slot at EACH original cascade position. Imports are
     * deliberately not reused: their dependent cascade sequence matters. */
    for(unsigned i=0;i<w->cached_count;i++){
        if(!strcmp(w->cached[i].url,url)&&
           ((!layer&&!w->cached[i].layer)||(layer&&w->cached[i].layer&&!strcmp(layer,w->cached[i].layer)))){
            w->slots++;w->reused++;
            g_ptr_array_add(w->sheets,w->cached[i].sheet);
            fprintf(stderr,"M20 CSS REUSE %s\\n",url);return;
        }
    }
    w->attempts++;
    m13_resource r={0};''')
rep('    add_css(w,css,strlen(css),base,media,layer,depth);','''    unsigned old_len=w->sheets->len;
    add_css(w,css,strlen(css),base,media,layer,depth);
    if(w->sheets->len>old_len&&w->cached_count<SHEET_CAP){
        ns_css_stylesheet *sh=g_ptr_array_index(w->sheets,w->sheets->len-1);
        if(!sh->imports||!sh->imports->len){
            unsigned i=w->cached_count++;
            w->cached[i].url=g_strdup(url);
            w->cached[i].layer=layer?g_strdup(layer):NULL;
            w->cached[i].sheet=sh;
        }
    }''')
rep('    ns_css_stylesheet_resolve_urls(s,base);','    m20_prune(w,s);\n    ns_css_stylesheet_resolve_urls(s,base);')
rep('    struct sheet_walk walk={.sheets=sheets,.doc=d};','''    struct sheet_walk walk={.sheets=sheets,.doc=d};
    /* Include inert template classes conservatively. Quirks and XML
     * documents disable this optimization rather than guessing case rules. */
    gboolean safe=!getenv("M20_NO_PRUNE")&&m20_names(&walk);''')
rep('    fprintf(stderr,"M14 CSS sheets=%u attempts=%u\\n",sheets->len,walk.attempts);','''    fprintf(stderr,"M14 CSS sheets=%u attempts=%u\\n",sheets->len,walk.attempts);
    fprintf(stderr,"M20 CSS rules=%u retained=%u reused=%u pruning=%d\\n",walk.rules_in,walk.rules_retained,walk.reused,safe);
    if(walk.classes)g_hash_table_destroy(walk.classes);
    if(walk.ids)g_hash_table_destroy(walk.ids);
    for(unsigned i=0;i<walk.cached_count;i++){g_free(walk.cached[i].url);g_free(walk.cached[i].layer);}''')
rep('    for(guint i=0;i<sheets->len;i++)ns_css_stylesheet_free(g_ptr_array_index(sheets,i));','''    for(guint i=0;i<sheets->len;i++){
        ns_css_stylesheet *sh=g_ptr_array_index(sheets,i);
        if(!sh)continue;
        for(guint j=i+1;j<sheets->len;j++)
            if(g_ptr_array_index(sheets,j)==sh)sheets->pdata[j]=NULL;
        ns_css_stylesheet_free(sh);
    }''')
p.write_text(s)
