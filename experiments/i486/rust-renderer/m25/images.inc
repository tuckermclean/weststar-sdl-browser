/* Image entries are owned by the live C document. The background worker
 * receives a URL copy and a ticket, never a DOM, box or cache pointer. */
static struct image_entry *
image_cache_entry(struct ns_image_cache *cache, const char *url)
{
    if (!cache || !url || !*url || strlen(url) > KEY_CAP)
        return NULL;
    for (unsigned i = 0; i < cache->count; i++)
        if (strcmp(cache->entries[i].key, url) == 0)
            return &cache->entries[i];
    if (cache->count == ENTRIES)
        return NULL;
    struct image_entry *entry = &cache->entries[cache->count++];
    entry->key = g_strdup(url);
    return entry;
}

ns_image *
ns_image_cache_peek(ns_image_cache *cache, const char *url)
{
    struct image_entry *entry = image_cache_entry(cache, url);
    if (!entry)
        return NULL;
    if (entry->attempted)
        return entry->img.loaded ? &entry->img : NULL;
    m13_resource resource = {0};
    if (!cache->fetch(cache->ctx, M13_IMAGE, url, &resource))
        resource.data = NULL;
    return image_cache_store(cache, entry, resource);
}

ns_image *
m25_image_placeholder(ns_image_cache *cache, const char *url)
{
    if (!cache->defer_fixed_images || !url || g_str_has_prefix(url, "data:"))
        return ns_image_cache_peek(cache, url);
    /* Keep relative keys usable. Stele resolves every request against the
     * document URL and applies the same policy as the synchronous fetch. */
    struct image_entry *entry = image_cache_entry(cache, url);
    return entry && (!entry->attempted || entry->img.loaded) ? &entry->img : NULL;
}

void
m25_image_visible(const ns_image *image)
{
    if (!image || image->loaded || !active || !active->cache.defer_fixed_images)
        return;
    for (unsigned i = 0; i < active->cache.count; i++) {
        struct image_entry *entry = &active->cache.entries[i];
        if (&entry->img == image) {
            entry->visible = !entry->attempted;
            return;
        }
    }
}

static int
m25_prepare_paint(m13_doc *document, int scroll, int previous)
{
    if (!document->cache.defer_fixed_images || scroll == previous)
        return previous;
    /* A shifted strip can retain visible placeholders that the painter does
     * not visit. Only force a full repaint if it needs to rediscover them. */
    for (unsigned i = 0; i < document->cache.count; i++) {
        struct image_entry *entry = &document->cache.entries[i];
        if (entry->visible) {
            entry->visible = FALSE;
            previous = -1;
        }
    }
    return previous;
}

uint64_t
m25_next_image(m13_doc *document, const char **url)
{
    static uint64_t next_ticket;
    if (!document || document != active)
        return 0;
    for (unsigned i = 0; i < document->cache.count; i++) {
        struct image_entry *entry = &document->cache.entries[i];
        if (entry->attempted || !entry->visible || entry->ticket)
            continue;
        entry->ticket = ++next_ticket;
        *url = entry->key;
        return entry->ticket;
    }
    return 0;
}

int
m25_finish_image(m13_doc *document, uint64_t ticket, const m13_resource *resource)
{
    if (!document || document != active || !ticket)
        return 0;
    for (unsigned i = 0; i < document->cache.count; i++) {
        struct image_entry *entry = &document->cache.entries[i];
        if (entry->ticket != ticket || entry->attempted)
            continue;
        gboolean visible = entry->visible;
        entry->visible = FALSE;
        m13_resource response = resource ? *resource : (m13_resource){0};
        ns_image *stored = image_cache_store(&document->cache, entry, response);
        return visible && stored;
    }
    return 0;
}
