/* Compiled into the same translation unit to test private parse/COW helpers. */
#define M06_CHECK(x) do { if (!(x)) { fprintf(stderr,"M06_PROBE_FAIL %d %s\n",__LINE__,#x); return 1; } } while (0)
_Static_assert(sizeof(ns_css_value) <= 128,"compact header");
int m06_payload_probe(void)
{
    ns_css_set_viewport(800,480);
    printf("M06_SIZE header_bytes=%zu calc_bytes=%zu shadow_bytes=%zu areas_bytes=%zu anim_bytes=%zu\n",
        sizeof(ns_css_value),sizeof(ns_css_calc_payload),sizeof(ns_css_shadow_list),sizeof(ns_css_areas),sizeof(ns_css_anim_list));
    M06_CHECK(sizeof(void*)!=4 || sizeof(ns_css_value)<=96);
    for (int i=0;i<40;i++) {
        ns_css_value *v=parse_value_for(NS_CSS_WIDTH,"calc(50% + 2em)");
        M06_CHECK(v && v->kind==NS_CSS_V_CALC);
        M06_CHECK(fabs(calc_font_size_px(v,10,16,12,19)-25)<1e-6);
        M06_CHECK(fabs(calc_font_size_px(v,20,16,24,19)-50)<1e-6);
        M06_CHECK(v->u.calc[0].em==2 && v->u.calc[0].pct==50);
        ns_style *s=ns_style_alloc();
        s->values[NS_CSS_WIDTH]=ns_css_value_dup(v);
        ns_css_value *copy=ns_css_value_cow(s,NS_CSS_WIDTH);
        M06_CHECK(copy!=v && copy->u.calc!=v->u.calc);
        copy->u.calc[0].em=5;
        M06_CHECK(v->u.calc[0].em==2);
        ns_style_free(s);ns_css_value_free(v);

        v=parse_value_for(NS_CSS_BOX_SHADOW,"2px 1px 3px #123456");
        M06_CHECK(v && v->kind==NS_CSS_V_SHADOW && v->u.shadow[0].n==1);
        s=ns_style_alloc();s->values[NS_CSS_BOX_SHADOW]=ns_css_value_dup(v);
        copy=ns_css_value_cow(s,NS_CSS_BOX_SHADOW);
        M06_CHECK(copy!=v && copy->u.shadow!=v->u.shadow);
        copy->u.shadow[0].s[0].x=30;
        M06_CHECK(v->u.shadow[0].s[0].x==2);
        ns_css_value *mix=ns_css_value_interpolate(v,copy,.5);
        M06_CHECK(mix && mix->kind==NS_CSS_V_SHADOW && mix->u.shadow[0].s[0].x==16);
        ns_css_value_free(mix);ns_style_free(s);ns_css_value_free(v);
        M06_CHECK(!parse_box_shadow("invalid"));

        v=parse_value_for(NS_CSS_GRID_TEMPLATE_AREAS,"\"hero hero\" \"left right\"");
        M06_CHECK(v && v->kind==NS_CSS_V_AREAS && v->u.areas[0].n_rects==3);
        s=ns_style_alloc();s->values[NS_CSS_GRID_TEMPLATE_AREAS]=ns_css_value_dup(v);
        copy=ns_css_value_cow(s,NS_CSS_GRID_TEMPLATE_AREAS);
        M06_CHECK(copy!=v && copy->u.areas!=v->u.areas);
        M06_CHECK(copy->u.areas[0].rects[0].name!=v->u.areas[0].rects[0].name);
        copy->u.areas[0].rects[0].name[0]='X';
        M06_CHECK(strcmp(v->u.areas[0].rects[0].name,"hero")==0);
        ns_style_free(s);ns_css_value_free(v);

        v=parse_anim_value("spin 1s linear 2",TRUE);
        M06_CHECK(v && v->kind==NS_CSS_V_ANIM && v->u.anim[0].n==1);
        s=ns_style_alloc();s->values[NS_CSS_ANIMATION]=ns_css_value_dup(v);
        copy=ns_css_value_cow(s,NS_CSS_ANIMATION);
        M06_CHECK(copy!=v && copy->u.anim!=v->u.anim);
        M06_CHECK(copy->u.anim[0].entries[0].name!=v->u.anim[0].entries[0].name);
        copy->u.anim[0].entries[0].name[0]='X';
        M06_CHECK(strcmp(v->u.anim[0].entries[0].name,"spin")==0);
        ns_style_free(s);ns_css_value_free(v);
    }
    w07_release_css_transients();
    puts("M06_PROBE_OK");
    return 0;
}
#undef M06_CHECK
