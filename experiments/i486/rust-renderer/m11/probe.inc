/* Verify sharing only for absent fields, append detachment, nested groups,
 * invalid-selector cleanup and independence from another live selector. */
#ifdef M11_PROBE
#define M11_CHECK(x) do {if(!(x)){fprintf(stderr,"M11_PROBE_FAIL %d %s\n",__LINE__,#x);return 1;}}while(0)
int m11_probe(void)
{
    for(unsigned repeat=0;repeat<20;repeat++){
        gboolean valid=FALSE;
        GPtrArray *ls=ns_css_parse_selector_list_checked("div, span.foo.bar[data-x=yes]:first-child, a:is(.x, [id]):not(.y), li:nth-child(2 of .a, .b)",&valid);
        M11_CHECK(valid&&ls->len==4);
        ns_css_simple *a=g_ptr_array_index(((ns_css_selector*)g_ptr_array_index(ls,0))->compounds,0);
        ns_css_simple *b=g_ptr_array_index(((ns_css_selector*)g_ptr_array_index(ls,1))->compounds,0);
        M11_CHECK(a->classes->len==0&&a->class_lens->len==0&&a->attrs->len==0&&a->pseudos->len==0);
        M11_CHECK(b->classes->len==2&&b->class_lens->len==2&&b->attrs->len==1&&b->pseudos->len==1);
        M11_CHECK(strcmp(g_ptr_array_index(b->classes,0),"foo")==0);
        M11_CHECK(g_array_index(b->class_lens,gsize,1)==3);
        GPtrArray *other=ns_css_parse_selector_list_checked("p",&valid);
        M11_CHECK(valid&&other->len==1);
        ns_css_simple *c=g_ptr_array_index(((ns_css_selector*)g_ptr_array_index(other,0))->compounds,0);
        M11_CHECK((c->classes==a->classes)==M11_COMPACT);
        M11_CHECK((c->class_lens==a->class_lens)==M11_COMPACT);
        M11_CHECK((c->attrs==a->attrs)==M11_COMPACT);
        M11_CHECK((c->pseudos==a->pseudos)==M11_COMPACT);
        g_ptr_array_free(ls,TRUE);
        GPtrArray *bad=ns_css_parse_selector_list_checked("div.foo,",&valid);
        M11_CHECK(!valid);g_ptr_array_free(bad,TRUE);
        M11_CHECK(c->classes->len==0&&c->attrs->len==0&&c->pseudos->len==0);
        g_ptr_array_free(other,TRUE);
    }
    puts("M11_PROBE_OK");return 0;
}
#endif
