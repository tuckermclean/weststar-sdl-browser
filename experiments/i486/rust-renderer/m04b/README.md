# M04b — mapped immutable raster sources

M04's renderer parsed/cascaded/laid out once and passed 947/947 persistence
comparisons. Both 16 MiB plain trials completed six frames, then the 90 s
watchdog killed the worker at requested scroll 3600. Instrumented 16 MiB
completed eight frames, then timed out during paint at scroll 9000 after a
356,000-byte raster read; only hundreds of KiB of guest MemAvailable remained.
No kernel OOM log. This does not establish which resource caused the stalls.

C02a already stored file metadata and capped the cache to one decoded
file-backed surface, but each ordinary texture paint copied an entire raw
BGRA raster into anonymous heap memory. That can coexist with kernel file
cache pages. M04b maps validated immutable BGRA files directly as read-only
source surfaces. The kernel can discard and re-read clean mapped pages
without swap. Existing one-surface eviction policy, filter semantics and
128-row viewport renderer remain intact. Writable copies are still used
for bitmap filters. Bounds/dimensions/header/file length are checked before
use; mapping failure does not silently allocate a heap copy. The last
surface reference, including any live gfx pattern, unmaps the data. No gfx
struct ABI change, no dependency additions, no source rewrite.

This is deliberately only for the **immutable predecoded BGRA replay**
format used by our offline test; it is not an implementation of network
image decoding or persistent browser disk caching. Guest filesystems and
replay data mounts are read-only. Do not use this source mapping with files
that could be mutated or truncated while mapped.

- Native i486 probe tests bytes, validation, source-pattern lifetime,
  unlink safety and final-reference unmapping.
- Preserve M04's exact one-shot band128 and full-height reference binaries.
- Repeat the M04 947-frame regression and guest tests without changing
  watchdogs, acceptance thresholds, or scroll sequence.
- One same-run cold 16 MiB control using the original M04 heap-copy worker.
  The two mapped cold sessions must still satisfy all original M04 gates.
- Extra guest counters: minor/major faults, CPU times and kernel direct-reclaim
  counters at frame boundaries, and wait4 fault counts even after watchdog.
  Compare to the same-run control; report missing kernel fields, not zeros.
- Mapped source pages still count as resident if touched; clean file-backed
  RSS is distinct from anonymous memory and can be reclaimed. Existing
  effects, font and layout scratch allocations are not bounded by this patch.
