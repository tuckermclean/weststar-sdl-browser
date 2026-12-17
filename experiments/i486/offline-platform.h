/* SPDX-License-Identifier: GPL-3.0-or-later
 * Explicitly single-threaded offline DOM/CSS experiment.
 * This header is forced in before the upstream platform headers. It exposes
 * only the POSIX services currently used by this source closure. Any new
 * platform dependency must be implemented deliberately, not silently stubbed.
 */
#ifndef WESTSTAR_I486_OFFLINE_PLATFORM_H
#define WESTSTAR_I486_OFFLINE_PLATFORM_H
#define NS_PLAT_H
#define NS_ENV_H
#include <stdint.h>
#include <stdbool.h>
#include <stdlib.h>
#include <time.h>
static inline const char *ns_getenv(const char *name) { return getenv(name); }
static inline int64_t ns_time_monotonic_us(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) abort();
    return (int64_t)t.tv_sec * 1000000 + t.tv_nsec / 1000;
}
#endif
