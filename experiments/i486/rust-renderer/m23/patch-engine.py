from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
anchor='m13_doc *m13_open(const uint8_t *html'
assert s.count(anchor)==1
s=s.replace(anchor,r'''/* Opt-in geometry trace. One entry per principal element box, including
 * inline atomics. Stable element-only sibling paths match a DOM snapshot. */
static int m23_path(const ns_node *n,char *out,size_t cap){
    const ns_node *chain[128];unsigned depth=0;
    for(;n;n=n->parent){
        if(n->kind!=NS_NODE_ELEMENT)continue;
        if(depth==128)return 0;
        chain[depth++]=n;
    }
    size_t used=0;
    while(depth){
        n=chain[--depth];unsigned index=1;
        if(n->parent)for(const ns_node *c=n->parent->first_child;c&&c!=n;c=c->next_sibling)
            if(c->kind==NS_NODE_ELEMENT)index++;
        int len=snprintf(out+used,cap-used,"/%s[%u]",n->name?n->name:"?",index);
        if(len<0||(size_t)len>=cap-used)return 0;
        used+=(size_t)len;
    }
    return used>0;
}
static void m23_field(FILE *out,const char *v){
    if(!v)return;
    for(unsigned i=0;v[i]&&i<1200;i++)
        fputc(v[i]=='\t'||v[i]=='\n'||v[i]=='\r'?' ':v[i],out);
}
static void m23_geometry(FILE *out,const ns_box *b,GHashTable *styles,unsigned depth,unsigned *count){
    if(!b||depth>512||*count>=16000)return;
    if(b->dom&&b->dom->kind==NS_NODE_ELEMENT&&b->style&&
       b->style==g_hash_table_lookup(styles,b->dom)&&b->kind!=NS_BOX_INLINE){
        char path[2048];
        if(m23_path(b->dom,path,sizeof path)){
            (*count)++;
            fprintf(out,"%s\t",path);m23_field(out,b->dom->name);
            fputc('\t',out);m23_field(out,ns_element_get_attr(b->dom,"id"));
            fputc('\t',out);m23_field(out,ns_element_get_attr(b->dom,"class"));
            fprintf(out,"\t%.3f\t%.3f\t%.3f\t%.3f",b->x,b->y,ns_box_border_width(b),ns_box_border_height(b));
            const ns_css_prop props[]={NS_CSS_DISPLAY,NS_CSS_POSITION,NS_CSS_GRID_TEMPLATE_COLUMNS,NS_CSS_GRID_TEMPLATE_ROWS,NS_CSS_ASPECT_RATIO,NS_CSS_HEIGHT,NS_CSS_MIN_HEIGHT,NS_CSS_MAX_HEIGHT,NS_CSS_FONT_SIZE,NS_CSS_OVERFLOW_Y};
            for(unsigned j=0;j<sizeof props/sizeof *props;j++){
                const ns_css_value *v=ns_style_get(b->style,props[j]);
                char *value=v?ns_css_value_serialize(v):NULL;
                fputc('\t',out);m23_field(out,value);g_free(value);
            }
            fputc('\n',out);
        }
    }
    for(const ns_box *c=b->first_child;c;c=c->next_sibling)m23_geometry(out,c,styles,depth+1,count);
    for(guint i=0;b->inline_atomics&&i<b->inline_atomics->len;i++)
        m23_geometry(out,g_array_index(b->inline_atomics,ns_inline_atomic,i).box,styles,depth+1,count);
}
''' + anchor)
anchor='    if(!d->styles||!d->root)goto fail;'
assert s.count(anchor)==1
s=s.replace(anchor,anchor+r'''
    const char *trace=getenv("M23_LAYOUT_TRACE");
    if(trace&&*trace){
        FILE *out=fopen(trace,"w");
        if(out){
            fprintf(out,"path\ttag\tid\tclass\tx\ty\tw\th\tdisplay\tposition\tgrid-template-columns\tgrid-template-rows\taspect-ratio\theight\tmin-height\tmax-height\tfont-size\toverflow-y\n");
            unsigned count=0;m23_geometry(out,d->root,d->styles,0,&count);
            fclose(out);fprintf(stderr,"M23 TRACE boxes=%u\n",count);
        }else fprintf(stderr,"M23 TRACE failed\n");
    }''')
# This diagnostic trace is opt-in and records no text, links or form values.
# Inline-size containers do not expose their block size to size queries or
# cqh/cqb. A height change cannot invalidate horizontal inline-size queries.
# Retain both dimensions for size containers and vertical writing modes.
old = """            ns_css_container_map_add(map,b->dom,type,name,b->content_width,b->content_height,
                wm&&(!strncmp(wm,"vertical",8)||!strncmp(wm,"sideways",8)));"""
new = """            gboolean vertical=wm&&(!strncmp(wm,"vertical",8)||!strncmp(wm,"sideways",8));
            double query_h=(!vertical&&!strcmp(type,"inline-size"))?0.0:b->content_height;
            ns_css_container_map_add(map,b->dom,type,name,b->content_width,query_h,vertical);"""
assert s.count(old)==1
s=s.replace(old,new)
p.write_text(s)
