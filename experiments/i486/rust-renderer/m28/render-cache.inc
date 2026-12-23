/* Only valid, document-anchored RGB rows enter the cache. A bitmap lets us
 * keep useful rows from a partially painted band without charging metadata
 * to every row of a long document. The current viewport owns its own RGB. */
#define CACHE_BAND_ROWS 32
struct cache_band {
    struct cache_band *next;
    int top;
    uint32_t valid;
    uint8_t pixels[];
};

static void remove_cache_band(m13_doc *d, struct cache_band **link)
{
    struct cache_band *band = *link;
    *link = band->next;
    free(band);
    d->cache_bytes -= sizeof(*band) + (size_t)d->width * 3 * CACHE_BAND_ROWS;
}

static void clear_scroll_cache(m13_doc *d)
{
    while (d->render_cache) remove_cache_band(d, &d->render_cache);
}

static int cache_distance(const m13_doc *d, int top, int scroll)
{
    return MAX(0, MAX(scroll - (top + CACHE_BAND_ROWS), top - (scroll + d->height)));
}

/* Bands are ordered from most to least recently used. Evict the most
 * distant band first, breaking ties with recency. */
static struct cache_band **cache_victim(m13_doc *d, int scroll)
{
    struct cache_band **victim = NULL;
    int distance = -1;
    for (struct cache_band **link = &d->render_cache; *link; link = &(*link)->next) {
        int candidate = cache_distance(d, (*link)->top, scroll);
        if (candidate >= distance) {
            distance = candidate;
            victim = link;
        }
    }
    return victim;
}

size_t m33_cache_budget(m13_doc *d, size_t limit, int scroll)
{
    if (!d) return 0;
    d->cache_limit = limit;
    while (d->cache_bytes > limit) remove_cache_band(d, cache_victim(d, scroll));
    return d->cache_bytes;
}

static struct cache_band *cached_band(m13_doc *d, int top, size_t stride,
                                      int scroll, gboolean create)
{
    for (struct cache_band **link = &d->render_cache; *link; link = &(*link)->next) {
        struct cache_band *band = *link;
        if (band->top == top) {
            *link = band->next;
            band->next = d->render_cache;
            d->render_cache = band;
            return band;
        }
    }
    size_t bytes = sizeof(struct cache_band) + stride * CACHE_BAND_ROWS;
    if (!create || bytes > d->cache_limit) return NULL;
    if (d->cache_bytes + bytes > d->cache_limit) {
        struct cache_band **victim = cache_victim(d, scroll);
        if (!victim || cache_distance(d, top, scroll) >
                       cache_distance(d, (*victim)->top, scroll))
            return NULL;
        remove_cache_band(d, victim);
    }
    struct cache_band *band = malloc(bytes);
    if (!band) return NULL;
    band->top = top;
    band->valid = 0;
    band->next = d->render_cache;
    d->render_cache = band;
    d->cache_bytes += bytes;
    return band;
}

static void invalidate_scroll_image(m13_doc *d, const struct image_entry *entry)
{
    if (!d || !d->render_cache) return;
    if (entry->untracked_paint) {
        clear_scroll_cache(d);
        return;
    }
    int top = entry->painted_top, bottom = entry->painted_bottom;
    if (bottom <= top) return;
    for (struct cache_band **link = &d->render_cache; *link;) {
        const struct cache_band *band = *link;
        if (band->top < bottom && band->top + CACHE_BAND_ROWS > top)
            remove_cache_band(d, link);
        else
            link = &(*link)->next;
    }
}

static gboolean cacheable_rows(const m13_doc *d, int scroll, uint8_t *unsafe_rows)
{
    // Never let cached pixels hide a pending image request. The renderer
    // must rediscover placeholders each time they intersect the viewport.
    for (unsigned i = 0; i < d->cache.count; ++i) {
        const struct image_entry *entry = &d->cache.entries[i];
        if (entry->attempted) continue;
        if (entry->untracked_paint) return FALSE;
        mark_rows(unsafe_rows, d->height, entry->painted_top - scroll, entry->painted_bottom - scroll, 0);
    }
    for (unsigned i = 0; i < d->risk_count; ++i)
        mark_rows(unsafe_rows, d->height, d->risks[i].top - scroll, d->risks[i].bottom - scroll, 1);
    return TRUE;
}

static void remember_scroll_rows(m13_doc *d, int prior, int scroll, int top, int end,
                                 const uint8_t *rgb, const uint8_t *dirty, size_t stride)
{
    if (!d->cache_limit) return;
    uint8_t unsafe_rows[MAX_H] = {0};
    if (!cacheable_rows(d, prior, unsafe_rows)) return;
    while (top < end) {
        int absolute = prior + top;
        int offset = absolute % CACHE_BAND_ROWS;
        int stop = MIN(end, top + CACHE_BAND_ROWS - offset);
        struct cache_band *band = NULL;
        for (int y = top; y < stop; ++y) {
            if (dirty[y] || unsafe_rows[y]) continue;
            if (!band) band = cached_band(d, absolute - offset, stride, scroll, TRUE);
            if (!band) break;
            int slot = offset + y - top;
            memcpy(band->pixels + slot * stride, rgb + y * stride, stride);
            band->valid |= 1u << slot;
        }
        top = stop;
    }
}

static int restore_scroll_rows(m13_doc *d, int scroll, uint8_t *rgb,
                               uint8_t *dirty, uint8_t *restored, size_t stride)
{
    if (!d->render_cache) return 0;
    uint8_t unsafe_rows[MAX_H] = {0};
    if (!cacheable_rows(d, scroll, unsafe_rows)) return 0;
    int count = 0;
    for (int y = 0; y < d->height;) {
        int row = scroll + y;
        int offset = row % CACHE_BAND_ROWS;
        int end = MIN(d->height, y + CACHE_BAND_ROWS - offset);
        struct cache_band *band = cached_band(d, row - offset, stride, scroll, FALSE);
        if (band) {
            for (int i = y; i < end; ++i) {
                int slot = offset + i - y;
                if (dirty[i] && !unsafe_rows[i] && (band->valid & (1u << slot))) {
                    memcpy(rgb + i * stride, band->pixels + slot * stride, stride);
                    dirty[i] = 0;
                    restored[i] = 1;
                    ++count;
                }
            }
        }
        y = end;
    }
    return count;
}
