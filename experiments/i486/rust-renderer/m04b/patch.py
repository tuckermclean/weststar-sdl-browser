"""File-backed raster source surfaces; generated experiment only."""
from pathlib import Path
import sys
mode,src,dst=sys.argv[1:4]
s=Path(src).read_text()
def rep(a,b):
    global s
    if s.count(a)!=1:raise ValueError(f"{mode}: anchor count {s.count(a)} for {a[:120]}")
    s=s.replace(a,b)
if mode=="gfx":
    rep("#include <stdlib.h>","#include <stdlib.h>\n#include <fcntl.h>\n#include <sys/stat.h>\n#include <sys/mman.h>\n#include <unistd.h>")
    # No ABI change: 0 is borrowed, 1 owns malloc, 2 owns a file map with an
    # eight-byte header. The final surface ref (including live patterns) unmaps.
    rep("    if (s->owns_data)\n        free(s->data);","""    if (s->owns_data == 2)
        munmap(s->data - 8, (size_t)s->stride * s->height + 8);
    else if (s->owns_data)
        free(s->data);""")
    s+='''
/* Read-only, immutable C02a replay file: little-endian width, height,
 * followed by premultiplied BGRA. i486 is little-endian. File-backed pages
 * can be reclaimed without swap. This is a source surface, never a target. */
gfx_surface_t *
m04b_gfx_map_bgra(const char *path, int width, int height)
{
    if (!path || width <= 0 || height <= 0 || width > 4096 || height > 4096)
        return NULL;
    size_t payload = (size_t)width * height * 4;
    if (payload > 4u * 1024u * 1024u) return NULL;
    size_t len = payload + 8;
    int fd = open(path, O_RDONLY);
    if (fd < 0) return NULL;
    struct stat st;
    if (fstat(fd, &st) || !S_ISREG(st.st_mode) || st.st_size != (off_t)len) {
        close(fd); return NULL;
    }
    unsigned char *base = mmap(NULL, len, PROT_READ, MAP_PRIVATE, fd, 0);
    close(fd);
    if (base == MAP_FAILED) return NULL;
    uint32_t dims[2];
    memcpy(dims, base, 8);
    if (dims[0] != (uint32_t)width || dims[1] != (uint32_t)height) {
        munmap(base, len); return NULL;
    }
    gfx_surface_t *surf = gfx_image_surface_create_for_data(base + 8,
        GFX_FORMAT_ARGB32, width, height, width * 4);
    if (gfx_surface_status(surf) != GFX_STATUS_SUCCESS) {
        gfx_surface_destroy(surf); munmap(base, len); return NULL;
    }
    surf->owns_data = 2;
    return surf;
}
'''
elif mode=="texture":
    rep('#include "texture.h"','#include "texture.h"\n#include "gfx.h"')
    s+='''
extern gfx_surface_t *m04b_gfx_map_bgra(const char *, int, int);
gfx_surface_t *m04b_texture_map_surface(ns_texture *t)
{
    if (!t || !t->raster_path) return NULL;
    return m04b_gfx_map_bgra(t->raster_path, t->width, t->height);
}
'''
elif mode=="paint":
    rep('extern gboolean c02a_texture_read(ns_texture *,guchar *,gsize);',
        'extern gboolean c02a_texture_read(ns_texture *,guchar *,gsize);\nextern gfx_surface_t *m04b_texture_map_surface(ns_texture *);')
    rep('''texture_surface_create(ns_texture *tex, int iw, int ih, const char *filter_kw)
{
    gfx_surface_t *surf = gfx_image_surface_create''','''texture_surface_create(ns_texture *tex, int iw, int ih, const char *filter_kw)
{
    if (!filter_kw && c02a_texture_is_file(tex)) {
        gfx_surface_t *mapped = m04b_texture_map_surface(tex);
        if (mapped)
            fprintf(stderr,"M04B_MAP bytes=%llu\\n",(unsigned long long)iw*ih*4);
        else
            fprintf(stderr,"M04B_MAP_ERROR width=%d height=%d\\n",iw,ih);
        return mapped;
    }
    /* CSS bitmap filters modify pixels, so preserve the writable copy path. */
    gfx_surface_t *surf = gfx_image_surface_create''')
else:raise ValueError(mode)
Path(dst).write_text(s)
