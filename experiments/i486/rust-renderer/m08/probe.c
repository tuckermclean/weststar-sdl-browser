/* Test the real compact record and ownership helpers, not a parallel model. */
#include "inline-store.h"
#include <assert.h>
#include <stdio.h>
#include <stdint.h>

int main(void) {
    GArray *a=m08_attr_array_new(), *b=m08_attr_array_new();
    const char *family="serif", *feature="kern", *lig="none", *src="asset-source";
    /* A deliberately non-trivial, rare payload with all simultaneously live fields. */
    ns_inline_control_data c={.box_w=123.125,.box_h=7.375,.native_chrome=1,
        .bg_image_src=src,.bg_image=(void *)(uintptr_t)123,.value_shown=1,
        .value_off=4,.value_len=5,.value_skip_cps=3};
    ns_inline_attr control={.kind=NS_INLINE_INPUT_FIELD,.start=10,.len=25,.control=&c};
    m08_attr_append(a,control);
    assert(g_array_index(a,ns_inline_attr,0).control!=&c);
    m08_attr_append(b,g_array_index(a,ns_inline_attr,0));
    assert(g_array_index(a,ns_inline_attr,0).control!=g_array_index(b,ns_inline_attr,0).control);
    g_array_index(b,ns_inline_attr,0).control->value_shown=0;
    assert(g_array_index(a,ns_inline_attr,0).control->value_shown==1);
    for(unsigned i=0;i<4096;i++){
        ns_inline_attr x={.kind=NS_INLINE_FONT_SIZE,.start=(gsize)i*123456,.len=9,.font_size_px=i+0.125};
        m08_attr_append(a,x);
    }
    for(unsigned i=0;i<4096;i++){
        ns_inline_attr x=g_array_index(a,ns_inline_attr,i+1);
        assert(x.start==(gsize)i*123456&&x.font_size_px==i+0.125&&x.len==9);
    }
    m08_attr_append(a,g_array_index(a,ns_inline_attr,0));
    assert(g_array_index(a,ns_inline_attr,a->len-1).control!=g_array_index(a,ns_inline_attr,0).control);
    ns_inline_attr meter={.kind=NS_INLINE_METER,.font_size_px=.625,.r=12,.g=23,.b=34,.a=255};
    ns_inline_attr features={.kind=NS_INLINE_FONT_FEATURES,.font_kerning=-1,.font_ligatures=lig,.font_features=feature};
    ns_inline_attr fam={.kind=NS_INLINE_FONT_FAMILY,.family=family};
    ns_inline_attr rise={.kind=NS_INLINE_RISE,.rise_px=-3.125};
    ns_inline_attr decoration={.kind=NS_INLINE_OVERLINE};
    m08_attr_append(b,meter);m08_attr_append(b,features);m08_attr_append(b,fam);
    m08_attr_append(b,rise);m08_attr_append(b,decoration);
    g_array_free(a,TRUE);
    ns_inline_control_data *p=g_array_index(b,ns_inline_attr,0).control;
    assert(p->box_w==123.125&&p->box_h==7.375&&p->native_chrome&&p->bg_image_src==src&&
           p->bg_image==(void *)(uintptr_t)123&&!p->value_shown&&p->value_off==4&&p->value_len==5&&p->value_skip_cps==3);
    meter=g_array_index(b,ns_inline_attr,1);assert(meter.font_size_px==.625&&meter.r==12&&meter.g==23&&meter.b==34&&meter.a==255);
    features=g_array_index(b,ns_inline_attr,2);assert(features.font_kerning==-1&&features.font_ligatures==lig&&features.font_features==feature);
    assert(g_array_index(b,ns_inline_attr,3).family==family);
    assert(g_array_index(b,ns_inline_attr,4).rise_px==-3.125);
    assert(g_array_index(b,ns_inline_attr,5).font_size_px==0);
    /* Exercise the real clear callback on individual removal and teardown. */
    g_array_remove_index(b,0);g_array_free(b,TRUE);
    printf("M08_SIZE inline_attr_bytes=%zu control_bytes=%zu ptr_bytes=%zu\n",
           sizeof(ns_inline_attr),sizeof(ns_inline_control_data),sizeof(void *));
    if(sizeof(void*)==4)assert(sizeof(ns_inline_attr)<=32);
    puts("M08_PROBE_OK");
    return 0;
}
