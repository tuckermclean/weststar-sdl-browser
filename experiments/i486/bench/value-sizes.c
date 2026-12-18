#include "css.h"
#include "layout.h"
#include "dom.h"
#include <stdio.h>
int main(void){
 printf("W07_SIZES value=%zu style=%zu box=%zu node=%zu tracks=%zu transform=%zu gradient=%zu shadow=%zu anim=%zu areas=%zu\n",sizeof(ns_css_value),sizeof(ns_style),sizeof(ns_box),sizeof(ns_node),sizeof(ns_css_tracks),sizeof(ns_css_transform),sizeof(ns_css_gradient),sizeof(ns_css_shadow_list),sizeof(ns_css_anim_list),sizeof(ns_css_areas));return 0;
}
