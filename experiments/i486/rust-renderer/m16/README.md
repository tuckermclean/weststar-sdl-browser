# M16 — diagnose the painter, then constrain culling

M15 reduced the number of repainted rows but its Wikipedia one-row paint still
spent about 428 ms inside `ns_paint` on the CI's QEMU user-mode 486 CPU. This
experiment retains the exact M15 static engine, bitmap font, replay, networking,
damage plan, and Rust shell. The default 400px culling margin is preserved.

## Diagnostic

`M16_PROFILE=1` records exclusive monotonic elapsed time (nanoseconds) and call
counts for each paint band: tree walk, child stacking/sorting, block painting,
inline work, text-layout construction, text drawing, list markers, images/media,
effect helpers, deferred layer processing, and remaining top-level setup.
Nested stage times are not double counted. Walk includes remaining transform,
clip, group, and scrollbar work outside the measured helpers. Text includes
gfx calls made by the bitmap drawing adapter; inline includes the remaining
inline attribute/chrome work. Counters record subtree culls and own-box culls.
Profiling is not enabled in the timing A/B runs. Scoped timing is diagnostic
and can perturb absolute times; exclusive accounting is checked for every band.

## Hypothesis test

`M16_CULL_MARGIN=64` is **opt-in and not accepted as a replacement**. The
existing 400px margin makes even a 1-row band visit a wide region of the
document; a smaller margin may reveal the cost of unnecessary painting, but
layout bounds are not guaranteed to contain all ink. Compare identical RGB
frames (including fixed/sticky, nested opacity, filters, transforms, local
backgrounds, negative z, distant shadows, and real pages). Record all
64px margin mismatches; the diagnostic workflow must pass default and
profile-enabled RGB parity, *not* assert that the unproven margin is safe.
Keep every diff. Report paired timing at identical offsets without clocks
enabled in the painter. CI QEMU userspace timing is not a cycle-accurate
measure of real 486 performance. No extra persistent viewport storage.

## Next

Use the exclusive census to choose the real optimization (ink bounds, bitmap
drawing, attribute passes, or stacking) and require exact reference parity in
the next candidate. Do not ship the diagnostic switch or narrow margin simply
because a few pages appear correct.
