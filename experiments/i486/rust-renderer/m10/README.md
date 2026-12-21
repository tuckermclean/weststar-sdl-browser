# M10 — locate the 10 MiB memory wall

M09 saved 418 KiB of retained style-vector allocation, preserved all 981
previous replay frames, and completed both 12 MiB Wikipedia sessions.
At 10 MiB the unchanged M08 and M09 renderers both timed out before the
first frame, with ~130–144k major faults. Kernel MemAvailable before
launch was about 3.7 MiB, versus ~4.1 MiB plain M09 idle anonymous RSS.

Do not infer a stall phase from the largest retained allocation. The goal
is to identify the operation in progress when direct reclaim becomes
catastrophic, before changing layout or DOM storage.

## Observer design

- Exact M09 control checksum and same unchanged PID1 as M09. Reuse
  M09 engine objects, no source changes to CSS, layout, rendering, or
  allocator. Diagnostic worker is generated from the exact plain
  persistent worker; stripping trace calls reproduces its source.
- Marker-only sibling: one bounded stderr record at each phase entry,
  including input, HTML parse, ownership, CSS fetch/parse, cascade,
  author/cache release, layout and transient release, first frame
  per-band surface/paint/pixels/destruction, every frame start/idle,
  cleanup and done. Retain no records in the renderer.
- Sample sibling: identical markers followed by a bounded stack-only
  reading of /proc/self/status and /proc/meminfo plus getrusage and
  CLOCK_MONOTONIC. Entry is emitted before sampling, so a final missing
  sample identifies the possibility that the observer itself stalled.
  No allocation interposition, smaps traversal or full M05 census.
- Process RSS fields are approximate kernel counters; guest IDLE still
  uses its unchanged smaps_rollup. Sampling can perturb the workload;
  marker-only and exact control establish an independent comparison.

## Matrix and gates

All three variants at 128 MiB on the same nine witness documents (nine
viewport CRC/geometry/CSS comparisons each); separate cold Wikipedia
and blank boots at 12 and 11 MiB, two independent cold boots per variant
at 10 MiB. Hash all workload inputs before and after. Fresh Wikipedia
snapshot is shared across variants, not assumed identical across runs.

Require valid boots and 128/12 MiB sessions with exact frame parity,
ordered trace entries and paired samples. At 10/11 MiB, an explicit
resource timeout/OOM with matching partial frames and complete blank
is valid evidence; a malformed trace, missing result, unrelated error,
or render mismatch is a failure. Require valid trace prefixes against
the same-run 128 MiB trace; final unmatched sample allowed only on a
failed constrained run, and diagnosis flags observer stall separately.
Report last phase, counters, time and observer cost. This is not an
optimization, new RAM floor claim or rerun of all 981 historical frames.
