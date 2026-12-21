/* SPDX-License-Identifier: GPL-3.0-or-later
 * M13A: intentionally small, single-threaded, non-reentrant C ABI.
 * Rust owns URL fetching and scratch storage. Returned resources are borrowed
 * until the next callback; the engine copies what it needs before then.
 * Exactly one live document (legacy engine has process-global state).
 */
#ifndef M13_ENGINE_H
#define M13_ENGINE_H
#include <stdint.h>
#include <stddef.h>
typedef struct m13_doc m13_doc;
typedef struct {
    const uint8_t *data;
    size_t len;
    uint32_t width, height;
    const char *final_url; /* CSS response base, borrowed until next callback. */
} m13_resource;
enum { M13_CSS = 1, M13_IMAGE = 2 };
typedef int (*m13_fetch)(void *, unsigned, const char *, m13_resource *);
m13_doc *m13_open(const uint8_t *, size_t, int, int, const char *, m13_fetch, void *);
int m13_height(const m13_doc *);
int m13_paint(m13_doc *, int, int, uint8_t *, size_t, int *);
int m13_hit(m13_doc *, int, int, int, char *, size_t);
void m13_close(m13_doc *);
#endif
