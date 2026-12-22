"""Insert the viewport image queue into the existing image cache."""

import sys
from pathlib import Path

path = Path(sys.argv[1])
source = path.read_text()


def replace(old, new):
    global source
    if source.count(old) != 1:
        raise SystemExit(f"Expected one anchor: {old}")
    source = source.replace(old, new, 1)


replace("struct ns_image_cache {", """struct image_entry {
    ns_image img;
    char *key;
    uint64_t ticket;
    gboolean attempted;
    gboolean visible;
};
struct ns_image_cache {""")
replace("    struct { ns_image img; char *key; } entries[ENTRIES];",
        "    gboolean defer_fixed_images;\n    struct image_entry entries[ENTRIES];")
start = source.index("ns_image *ns_image_cache_peek(")
end = source.index("ns_image *ns_image_cache_insert_encoded(", start)
old_cache = source[start:end]
start_decode = old_cache.index("    int width=r.width")
decode = old_cache[start_decode:].replace("c->entries[i].key", "entry->key")
source = source[:start] + """static ns_image *image_cache_store(struct ns_image_cache *c,
                                   struct image_entry *entry, m13_resource r)
{
    ns_image *im = &entry->img;
    const char *url = entry->key;
    entry->attempted = TRUE;
    if (!r.data) return NULL;
""" + decode + '#include "../../experiments/i486/rust-renderer/m25/images.inc"\n' + source[end:]
replace("m13_fetch fetch,void *ctx){\n    if(active",
        "m13_fetch fetch,void *ctx,int defer_fixed_images){\n    if(active")
# The private ABI header still declares M13's original signature. Give the
# changed entry point a new name instead of relying on implicit arguments.
replace("m13_doc *m13_open(const", "m13_doc *m25_open(const")
replace("    active=d;d->width=w;", """    d->cache.defer_fixed_images = defer_fixed_images &&
        (g_str_has_prefix(base, "https://") || g_str_has_prefix(base, "http://"));
    active=d;d->width=w;""")
replace("    uint8_t dirty[MAX_H]={0};",
        "    previous = m25_prepare_paint(d, scroll, previous);\n    uint8_t dirty[MAX_H]={0};")
path.write_text(source)
