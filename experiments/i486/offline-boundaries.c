/* SPDX-License-Identifier: GPL-3.0-or-later
 * Unsupported services are not simulated. The local fixture must not invoke
 * URL resolution or JS-regex validation; if it does, fail visibly.
 */
#include <stdio.h>
#include <stdlib.h>
#include "net.h"
#include "image.h"
#include "regex.h"
static void unavailable(const char *s) {
    fprintf(stderr, "OFFLINE PROBE: unsupported service reached: %s\n", s);
    abort();
}
char *ns_url_resolve(const char *base, const char *href) {
    (void)base; (void)href; unavailable("URL resolution"); return NULL;
}
gboolean ns_url_is_valid_absolute(const char *url) {
    (void)url; unavailable("URL validation"); return FALSE;
}
gboolean ns_regex_pattern_attribute_matches(const char *value,const char *pattern) {
    (void)value; (void)pattern; unavailable("JS regex validation"); return FALSE;
}
/* This profile has no image decoding at all. */
gboolean ns_image_supports_mime(const char *mime) { (void)mime; return FALSE; }
