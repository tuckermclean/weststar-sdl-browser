"""M08: smaller tagged inline attrs, rare owned form payload, focused growth policy."""
import re, shutil, sys
from pathlib import Path

src, dst = map(Path, sys.argv[1:3])
assert not dst.exists(), dst
shutil.copytree(src, dst)

def once(s, a, b):
    assert s.count(a) == 1, (a, s.count(a))
    return s.replace(a, b, 1)

# Preserve size_t offsets, doubles, borrowed references and tagged values.
p = dst / "layout.h"
s = p.read_text()
a = s.index("typedef struct ns_inline_attr {")
b = s.index("} ns_inline_attr;", a) + len("} ns_inline_attr;")
s = s[:a] + '''/* Rare control-specific fields, owned separately by each attr array entry. */
typedef struct ns_inline_control_data {
    double box_w, box_h;
    gboolean native_chrome;
    const char *bg_image_src;
    void *bg_image;
    gboolean value_shown;
    gsize value_off, value_len;
    glong value_skip_cps;
} ns_inline_control_data;

typedef struct ns_inline_attr {
    ns_inline_attr_kind kind;
    gsize start, len;
    const ns_node *dom;
    const ns_style *style;
    union {
        /* Progress/meter use both fraction and color. Plain color attrs
         * leave font_size_px at zero, as do decoration-only attrs. */
        struct { double font_size_px; guint8 r, g, b, a; };
        double rise_px;
        int font_weight;
        int font_stretch;
        struct {
            int font_kerning;
            const char *font_ligatures;
            const char *font_features;
        };
        const char *font_variations;
        const char *family;
        ns_inline_control_data *control;
    };
} ns_inline_attr;

static inline gboolean
ns_inline_attr_has_control(ns_inline_attr_kind k)
{
    switch (k) {
    case NS_INLINE_INPUT_FIELD:
    case NS_INLINE_INPUT_FIELD_FOCUSED:
    case NS_INLINE_BUTTON:
    case NS_INLINE_CHECKBOX:
    case NS_INLINE_CHECKBOX_CHECKED:
    case NS_INLINE_RADIO:
    case NS_INLINE_RADIO_CHECKED:
        return TRUE;
    default:
        return FALSE;
    }
}
''' + s[b:]
p.write_text(s)

# Dedicated geometric growth by element count. Existing ordinary array
# capacity/zero/clear semantics are unchanged. Avoid arithmetic overflow.
p = dst / "core/ns-array.h"
s = p.read_text()
s = once(s, "NsArray *ns_array_new(int zero_terminated, int clear, unsigned int element_size);",
         "NsArray *ns_array_new(int zero_terminated, int clear, unsigned int element_size);\n"
         "NsArray *ns_array_compact_new(unsigned int element_size);")
p.write_text(s)
p = dst / "core/ns-array.c"
s = p.read_text()
s = once(s, "#include <string.h>", "#include <string.h>\n#include <limits.h>")
s = once(s, "    unsigned int clear : 1;", "    unsigned int clear : 1;\n    unsigned int compact : 1;")
s = once(s, "    a->clear = clear ? 1 : 0;", "    a->clear = clear ? 1 : 0;\n    a->compact = 0;")
s = once(s, "    if (want > a->elt_capacity) {\n        size_t bytes = 16;",
         '''    if (a->compact) {
        if (want < a->len || want > SIZE_MAX / a->elt_size)
            ns_mem_fatal("compact array overflow", want, a->elt_size);
        if (want > a->elt_capacity) {
            size_t limit = SIZE_MAX / a->elt_size;
            if (limit > UINT_MAX) limit = UINT_MAX;
            size_t old = a->elt_capacity;
            size_t step = old / 2;
            if (!step) step = 1;
            size_t cap = step > limit - old ? limit : old + step;
            if (cap < want) cap = want;
            a->data = ns_realloc_n(a->data, cap, a->elt_size);
            a->elt_capacity = (unsigned int)cap;
        }
        return;
    }
    if (want > a->elt_capacity) {
        size_t bytes = 16;''')
s = once(s, "static char *\nns_array_release", '''NsArray *
ns_array_compact_new(unsigned int element_size)
{
    NsRealArray *a = (NsRealArray *)ns_array_new(0, 0, element_size);
    a->compact = 1;
    return (NsArray *)a;
}

static char *
ns_array_release''')
p.write_text(s)
shutil.copyfile(Path(__file__).with_name("inline-store.h"), dst / "inline-store.h")

p = dst / "layout.c"
s = p.read_text()
s = once(s, '#include "layout.h"', '#include "layout.h"\n#include "inline-store.h"')
old = "g_array_new(FALSE, FALSE, sizeof(ns_inline_attr))"
assert s.count(old) == 3, s.count(old)
s = s.replace(old, "m08_attr_array_new()")
# All three attr-array constructors and all 41 appends are explicitly covered.
pat = r"g_array_append_val\(((?:\w+->)?attrs), (\w+)\)"
s, n = re.subn(pat, r"m08_attr_append(\1, \2)", s)
assert n == 41, n
s = once(s, '''    ns_inline_attr a = {
        .kind = k, .start = start, .len = end - start, .dom = dom,
        .box_w = bw, .box_h = bh,
        .native_chrome = !control_prefers_css_chrome(k, dom, s),
        .style = s,
        .bg_image_src = bg_image_src,
        .bg_image = bg_image,
    };''', '''    ns_inline_control_data payload = {
        .box_w = bw, .box_h = bh,
        .native_chrome = !control_prefers_css_chrome(k, dom, s),
        .bg_image_src = bg_image_src, .bg_image = bg_image,
    };
    ns_inline_attr a = {
        .kind = k, .start = start, .len = end - start, .dom = dom,
        .style = s, .control = &payload,
    };''')
# Check discriminant before any control payload access; all other control
# field readers in layout/paint already select specific control kinds.
s = once(s, "    if (!r || !r->style) return r && r->box_w > 0 ? r->box_w : 0;",
         "    if (!r || !ns_inline_attr_has_control(r->kind)) return 0;\n"
         "    if (!r->style) return r->box_w > 0 ? r->box_w : 0;")
s = once(s, "        if (out.bg_image_src) {", "        if (ns_inline_attr_has_control(out.kind) && out.bg_image_src) {")
s = once(s, "            if (copy.value_shown && is > a->start) copy.value_shown = FALSE;",
         '''            ns_inline_control_data payload;
            if (ns_inline_attr_has_control(copy.kind)) {
                payload = *copy.control;
                copy.control = &payload;
                if (copy.value_shown && is > a->start) copy.value_shown = FALSE;
            }''')
s = once(s, "            if (copy.bg_image_src) {",
         "            if (ns_inline_attr_has_control(copy.kind) && copy.bg_image_src) {")
s = once(s, '''            if (r->dom != field || !r->value_shown ||
                (r->kind != NS_INLINE_INPUT_FIELD &&
                 r->kind != NS_INLINE_INPUT_FIELD_FOCUSED))''',
         '''            if (r->dom != field ||
                (r->kind != NS_INLINE_INPUT_FIELD &&
                 r->kind != NS_INLINE_INPUT_FIELD_FOCUSED) || !r->value_shown)''')
ctrl_fields = r"(box_w|box_h|native_chrome|bg_image_src|bg_image|value_shown|value_off|value_len|value_skip_cps)"
s, n = re.subn(r"\b(r|fa)->" + ctrl_fields + r"\b", r"\1->control->\2", s)
assert n >= 20, n
s, n = re.subn(r"\b(out|copy)\." + ctrl_fields + r"\b", r"\1.control->\2", s)
assert n == 8, n
p.write_text(s)

p = dst / "paint.c"
s = p.read_text()
s = once(s, "ns_image *img = r && r->bg_image ? r->bg_image : NULL;",
         "ns_image *img = r && ns_inline_attr_has_control(r->kind) ? r->bg_image : NULL;")
s, n = re.subn(r"\br->" + ctrl_fields + r"\b", r"r->control->\1", s)
assert n >= 10, n
p.write_text(s)

# Same census schema: account for the candidate's sidecars in array storage.
old = Path(sys.argv[3]).read_text()
s = once(old, "        node_ref(c,a->dom);style_ref(c,a->style);",
         '''        node_ref(c,a->dom);style_ref(c,a->style);
        if(ns_inline_attr_has_control(a->kind)){
            claim(c,BOX_ARRAY_DATA,a->control);
            c->array_logical_bytes+=sizeof(ns_inline_control_data);
        }''')
(dst / "m08-census.c").write_text(s)
