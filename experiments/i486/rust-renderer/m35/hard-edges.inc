/* Scan at pixel centers and send opaque spans. The coverage integrator
 * remains available for the normal antialiased painter. */
typedef struct {
    int first, last, direction;
    double x, step;
} hard_edge;

static int cmp_hard_edge(const void *a, const void *b)
{
    return ((const hard_edge *)a)->first - ((const hard_edge *)b)->first;
}

static int raster_hard_edges(const gfx_polygon *poly, gfx_fill_rule_t rule,
                             int x0, int y0, int x1, int y1,
                             gfx_span_func span, void *closure)
{
    size_t count = poly->edges.len;
    int width = x1 - x0;
    hard_edge *edges = malloc(count * sizeof *edges);
    hard_edge **active = malloc(count * sizeof *active);
    int *crossings = calloc((size_t)width, sizeof *crossings);
    if (!edges || !active || !crossings) {
        free(edges);
        free(active);
        free(crossings);
        return 0;
    }
    size_t used = 0;
    for (size_t i = 0; i < count; ++i) {
        const gfx_edge *e = &GFX_VEC_AT(&poly->edges, gfx_edge, i);
        int first = (int)fmax(y0, ceil(e->y0 - 0.5));
        int last = (int)fmin(y1, ceil(e->y1 - 0.5));
        if (first >= last) continue;
        double dy = e->y1 - e->y0, dx = e->x1 - e->x0;
        double fraction = (first + 0.5 - e->y0) / dy;
        edges[used++] = (hard_edge){first, last, (int)e->dir,
                                   e->x0 + dx * fraction,
                                   last - first > 1 ? dx / dy : 0};
    }
    qsort(edges, used, sizeof *edges, cmp_hard_edge);
    size_t next = 0, nactive = 0;
    for (int y = y0; y < y1; ++y) {
        while (next < used && edges[next].first == y)
            active[nactive++] = &edges[next++];
        int left = width, right = -1;
        for (size_t i = 0; i < nactive;) {
            hard_edge *e = active[i];
            if (e->last <= y) {
                active[i] = active[--nactive];
                continue;
            }
            double crossing = e->x - x0 - 0.5;
            e->x += e->step;
            ++i;
            if (crossing > width - 1) continue;
            int x = crossing <= 0 ? 0 : (int)ceil(crossing);
            crossings[x] += e->direction;
            if (x < left) left = x;
            if (x > right) right = x;
        }
        int winding = 0, start = -1;
        for (int x = left; x <= right; ++x) {
            winding += crossings[x];
            crossings[x] = 0;
            int covered = rule == GFX_FILL_RULE_EVEN_ODD ? (winding & 1) : winding != 0;
            if (covered && start < 0)
                start = x;
            else if (!covered && start >= 0) {
                span(closure, y, x0 + start, x - start, NULL);
                start = -1;
            }
        }
        if (start >= 0) span(closure, y, x0 + start, width - start, NULL);
    }
    free(crossings);
    free(active);
    free(edges);
    return 1;
}
