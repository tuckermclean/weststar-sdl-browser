# M05 — retained document memory audit

**Question:** What remains alive after laying out Wikipedia, and how much of
that is document structure, style, layout, paint caches, or allocator retention?
M04b already demonstrated three cold 16 MiB guest trials. This is a diagnostic
milestone, not a modification of the shipping renderer or a new RAM claim.

## Measurement

- Preserve the M04b persistent mapped-raster binary byte-for-byte.
- Use two diagnostic siblings: RSS/checkpoints only and allocator profiling +
  direct object census. All three run in separate swapless 128 MiB Linux i486
  guests, because profiler metadata must not compete with the renderer's RAM.
- Seven specimens: blank, Wikipedia (486), Zen Garden 214, cache pressure,
  repeated styles, distinct styles, and band/effect boundaries. Nine scroll
  requests per specimen revisit the top after deep scrolling.
- Require matching frame CRC32, geometry, scroll positions, CSS counter and
  successful process protocol across all 126 diagnostic/control comparisons.
  This is checksum parity, not a new pixel-by-pixel regression run.
- Census after layout, after the first frame, and at final idle. Count unique
  objects, style vectors, direct DOM/style references, and deduplicated exact
  *tracked allocation bases*. Opaque allocations are not assigned guessed sizes.
- Only after QUIT: drop paint layouts, free boxes, release layout transients,
  free computed styles, free DOM, drop stylesheet cache and release CSS
  transients. Measure every difference in live requested/usable allocations
  and stage-only RSS. This order is used for attribution, not to imply these
  operations are safe while the document remains displayed.
- Resolve all live allocation return addresses at release and output against
  the profiled ELF's symbols; retain raw serial logs and per-checkpoint origin
  accounting. The profiler probe must pass in qemu-i386 -cpu 486.

## Interpretation and limits

Live requested heap is not RSS; neither is a directly claimed allocation
a complete representation of its object's owned graph. Allocator arenas,
pool slack, cached mapped image pages, transient peaks, stack, libc internals
and untracked allocation paths can explain the gap. Profile overhead is
intentionally excluded from tracked live heap, but includes resident pages.
Use stage and control for RSS, and profile for allocation attribution.
Direct references are a lower bound on reachability, not permission to
discard anything. Teardown deltas are sensitive to order and shared ownership.
The results are a basis for a *subsequent* measured compaction experiment.

Run the workflow **M05 retained document memory audit**. The artifact
`m05-retained-memory` contains summary.md, results.json, raw guest logs,
profile symbols, binary sizes and kernel provenance. Acceptance is about
measurement integrity, not a prescribed savings threshold.
