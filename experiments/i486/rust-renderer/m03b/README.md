# M03b — early stylesheet lifetime release (isolated, one-shot worker)

M03 reduced Wikipedia's measured peak renderer RSS from 14.09 MiB to
11.41 MiB (451 property vectors for 2,540 style shells), with identical
framebuffers over 212 C02a pages. The plain M03 executable was unchanged in
size. Wikipedia still failed in the 16 MiB guest. The baseline and M03
candidate had different available memory at entry in that previous trial.

M03b modifies **only the generated worker schedule**. All three plain
executables share the M03 compact CSS ABI, engine objects, assets and
viewport. The control is copied from the unmodified M03 build.

- weststar-vector: existing M03 control, free sheets/caches after layout.
- weststar-author: free the collected author sheets together with their
  rule indexes immediately after the final cascade and relayout-leave.
- weststar-all: author release plus call the existing one-shot
  w07_release_css_transients() before layout (UA sheets, parsed stylesheet
  caches, declaration and style-text caches, memo, free style shells).
  The existing late cache/layout cleanup still runs to release any new
  transients produced by layout. No additional engine code is changed.

Computed property vectors own property value references; custom property
maps own strings and parent references. Test the lifetime assumption directly:
serialize all computed properties including pseudo-element styles, free the
author sheet and caches, churn freed heap space, compare fingerprints and
check inherited colors, pseudo shell/vector identity, and font-size COW.

This is an experiment in the one-shot offline worker: no subsequent
cascade, animations, dynamic DOM or incremental restyle. It is not a
proposal to delete stylesheets for a general browser. A successful
regression gate is evidence for the tested paths, not a proof of all
possible lifetime safety.

## Measurements and gates

- Same pinned static i486-musl builder; no new libraries; all ordinary
  renderers and stage siblings must be ELF32 and static.
- Six variants in actual 128 MiB swapless emulated 486 Linux, across the
  nine M03 replay cases. Compare guest framebuffer CRC/size, computed
  document height, linked CSS count and successful exit. Checkpoint twins
  take identical extra after-author and after-CSS checkpoints, even for the
  control; record live style vector counts and RSS. Primary peak comparisons
  use the ordinary binaries, without checkpoint overhead.
- All 212 C02a frames must match M03 byte for byte (including READY header
  and linked CSS sequence) for BOTH early release variants, in a restricted
  no-network container. Also test three below-fold offsets on each of the
  four real pages: 224 viewport comparisons per variant. This is a
  nonregression comparison, not a new independent browser oracle.
- Fresh 16 MiB swapless boot per plain variant; run Wikipedia first,
  then blank. Report available memory at entry, success and matching CRC,
  exit status, peak RSS, watchdog timeout and any explicit kernel OOM log.
  If the fully early-release candidate still fails, run its checkpointed
  twin on a separate cold 16 MiB boot to locate the last stage. This
  diagnostic can have different memory/timing behavior and cannot stand
  in for the plain candidate.
- Require all roomy guest, native framebuffer and lifetime gates. Require
  a recorded cold 16 MiB trial for each ordinary variant; a low-RAM
  failure is itself useful data and does not fail the correctness gate.

Requested savings need not equal RSS reduction because allocators can
retain free pages. No guaranteed RAM savings, 16 MiB success, real silicon
performance or broad web compatibility. Asset replays still rely on
offline predecoded rasters and bounded external CSS. Further scratch-array
trimming, compacting layout arrays, and viewport virtualization remain
separate experiments.

Artifact: m03b-early-css-release. The new workflow only triggers on its own
experiment sources.
