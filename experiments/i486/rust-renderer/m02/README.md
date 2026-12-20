# M02 — actual live memory attribution

Measurement only, on top of unchanged C02a and the proven M01 swapless
i486 Linux 6.12 kernel/guest monitor. The 128 MiB diagnostic guest avoids
memory pressure from profiler bookkeeping. This is not a minimum RAM test.

Three executables use exactly the same replay corpus and 800×480 viewport:

* `weststar-cache`: byte-for-byte C02a control from its existing build.
* `weststar-stage`: C02a with only checkpoints around worker stages, reading
  guest /proc/self/smaps_rollup. No allocation wrappers.
* `weststar-profile`: same stages plus live allocation accounting using
  linker wrapping of malloc/calloc/realloc/free/strdup/strndup and nscore
  allocator entry points. Recompiles only ns-mem without LTO to retain
  externally observable calls. All other layout/cascade/paint sources remain
  unchanged. Shadow hash tables don't modify the allocation sizes or headers.

Each allocation has an owning phase, originating return address, requested
bytes and malloc_usable_size. Realloc retains the prior owner when known.
Global requested-byte high water and its phase composition are captured on
each new high. Each stage reports totals, counts, peaks, and top 16 live sites.
The actual guest RSS of the checkpoint-only and stock control are the
residency reference. Profiler resident memory includes the shadow tables;
do not mistake this for renderer memory. Cumulative requested bytes are
not live memory. Symbol attribution is best-effort with LTO; no claim to
object-level accounting of Lexbor arenas, unwrapped libc internals, allocator
metadata/free pages, mmap, static memory or stack. Untracked frees and
untracked reallocs are explicit counters. Realloc internal temporary peaks
are not observable by this bookkeeping.

Acceptance:
- local and target allocator calibration (including nscore and realloc)
- all seven bounded M01 cases available and static ELF32 binaries
- actual i486 guest boots, has no swap, and passes M01 calibration
- stock, checkpoint-only and profiled renderers return exact matching
  framebuffer CRC, document height, stylesheet count, and output size
- every checkpoint present, with conserved phase totals and no dropped
  allocations, unknown zero-size realloc semantics, or accounting errors
- report global live peak by originating phase and resolved callsites at
  layout and paint; compare stage-only and stock actual guest RSS

No claim to a compatibility improvement, memory reduction, or 8/16 MiB
support. Results identify the next experiment, not a new architecture.
