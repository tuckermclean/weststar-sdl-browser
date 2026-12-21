/* M08 experimental layout storage: arrays own their rare control payloads.
 * Plain attrs have no secondary allocation. Borrowed DOM/style/image pointers
 * retain exactly the same lifetime as M06. Copies are independent.
 */
#ifndef M08_INLINE_STORE_H
#define M08_INLINE_STORE_H
#include "layout.h"
#include "ns-array.h"
#include <stdlib.h>

static void m08_attr_clear(void *ptr) {
    ns_inline_attr *a = ptr;
    if (ns_inline_attr_has_control(a->kind)) g_free(a->control);
}

static GArray *m08_attr_array_new(void) {
    GArray *a = ns_array_compact_new(sizeof(ns_inline_attr));
    g_array_set_clear_func(a, m08_attr_clear);
    return a;
}

/* The source may be a short-lived initializer, a raw array, or a sibling.
 * Snapshot before append, including when it came from the destination itself. */
static void m08_attr_append(GArray *dst, ns_inline_attr a) {
    if (ns_inline_attr_has_control(a.kind)) {
        if (!a.control) abort();
        ns_inline_control_data *clone = g_new(ns_inline_control_data, 1);
        *clone = *a.control;
        a.control = clone;
    }
    g_array_append_val(dst, a);
}
#endif
