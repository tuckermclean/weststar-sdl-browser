"""Tell the X11 shell about direct stylesheet links before the ordered walk."""
from pathlib import Path
import sys

engine = Path(sys.argv[1])
source = engine.read_text()
anchor = "static void collect(m13_doc *d,GPtrArray *sheets,const char *base){"
assert source.count(anchor) == 1
source = source.replace(anchor, """static void look_ahead_css(m13_doc *d, const char *base)
{
    if (!g_str_has_prefix(base,"http://") && !g_str_has_prefix(base,"https://"))
        return;
    m13_resource marker = {0};
    if (!d->cache.fetch(d->cache.ctx, 4, base, &marker)) return;
    unsigned links = 0;
    for (ns_node *n = d->dom; n && links < 8;) {
        if (ns_node_is_tag(n,NS_TAG_LINK) &&
            rel_has_sheet(ns_element_get_attr(n,"rel"))) {
            const char *href = ns_element_get_attr(n,"href");
            const char *media = ns_element_get_attr(n,"media");
            if (href && (!media || !*media || ns_css_media_query_matches(media))) {
                char *url = ns_url_resolve(base,href);
                if (url && strlen(url) <= KEY_CAP) {
                    d->cache.fetch(d->cache.ctx, 3, url, &marker);
                    ++links;
                }
                g_free(url);
            }
        }
        if (n->first_child) { n = n->first_child; continue; }
        while (n != d->dom && !n->next_sibling) n = n->parent;
        if (n == d->dom) break;
        n = n->next_sibling;
    }
}

""" + anchor + "\n    look_ahead_css(d, base);")
anchor = '    fprintf(stderr,"M14 CSS sheets=%u attempts=%u\\n",sheets->len,walk.attempts);'
assert source.count(anchor) == 1
source = source.replace(anchor, """    m13_resource marker = {0};
    d->cache.fetch(d->cache.ctx, 5, base, &marker);
""" + anchor)
engine.write_text(source)
