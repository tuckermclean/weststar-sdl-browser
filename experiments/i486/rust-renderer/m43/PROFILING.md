# Page-level profiling contract, version 1

The candidate keeps its original counters and A/B controls. The adapter
turns diagnostic lines into newline-delimited JSON without allocating
an event history or drawing charts in the i486 browser. It also works on
saved stderr from older builds. CI checks the compiled controls on
`out/i486-cd/weststar`, captures a page with detailed paint profiling, and
checks the contract against real X11 scroll, memory, history, and hover logs.

## Capture

```sh
d=experiments/i486/rust-renderer/m43
python3 "$d/profile.py" --check out/i486-cd/weststar
python3 "$d/profile.py" --detail -- qemu-i386 -cpu 486 out/i486-cd/weststar \
    --x11 file://"$PWD"/out/replay/corpus/wikipedia-486/index.html > trial.jsonl
python3 "$d/profile.py" < "$d/evidence/32/serial.log" > cold.jsonl
cmp cold.jsonl "$d/evidence/32/pages.jsonl"
```

On the CD, profile a session from the shell with
`M15_PROFILE=1 /weststar/start 2>/tmp/page.log`. For a serial collector use
`M15_PROFILE=1 /weststar/start >/dev/ttyS0 2>&1` on a VM with an automation
UART. On a guest with little RAM, stream to the host. Logs in /tmp consume
guest RAM. Keep private traces private. Raw stderr can contain full URLs,
query strings, local paths and layout identifiers. The JSON adapter
only emits named renderer events and numeric fields.

Default capture enables M15. Add `--detail` to turn on the stage, text and
SVG probes. Host elapsed time is sampled as stderr arrives. Emulator speed
and serial blocking affect it. Compare guest presentation markers with
guest input milliseconds for held-clock measurements. QEMU user-mode
checks validate pixels, counters and instruction compatibility. The host
clock on those checks does not measure a DX2.

## Page and frame semantics for the future status window

[Example session](evidence/32/pages.jsonl) and [the adapter](profile.py)
are the versioned event contract. Each row has `schema`, `line`, `page`,
`event` and `values`. Live wrapper sessions also carry `host_elapsed_us`.
Line preserves the source order. Page zero means pre-document work.
A document or history restore advances the page number. The early Back
snapshot and its restore share one page. A same-document fragment, scroll,
resize, style change and text zoom belong to the current page. A failed
navigation before document creation has no new page identifier. Use one
input per browser process. Labels come from the benchmark case or a future
chrome session. The numbers are sufficient for a local per-page timeline.

| Chart | Records and units |
| --- | --- |
| First paint and completion | M14 OPEN_US and M18 FIRST / PREVIEW / FINAL_PRESENT_US are elapsed microseconds. First is the first browser band. Final can precede deferred assets. |
| Document costs | M13 document/sheet byte counts, M14 CSS attempts, M19 budgets, M20 retained rules, M22 convergence, M27 HTML + sheets, cascade and layout in µs. |
| Frame and scroll | M29 begin/interruption, M15 rows, passes, setup, raster, pack, teardown, M28 presentation µs, M30 relayout. Repaints can occur repeatedly at one offset. |
| Paint hot spots | M16 per-pass exclusive nanoseconds and call counts, M17 fast/legacy text and skipped lines, M35 SVG µs and smoothing. |
| Pressure and history | M31 cached rows, M33 memory, bands, Back saves/previews and uploads, M34 restored content and reused assets. Memory availability uses KiB. Budget, retained rows, Back and evictions use bytes in MEMORY. |
| Update area | M41 raster bounds and changed pixels, rows and rectangles. M42 bounded top/bottom. Changed pixel count describes transfer damage. Rows painted describes CPU work. |

Graph the latest progressive frame and distinct completed actions. Preserve
event order across the first band, delayed images and subsequent interaction.
A phase nested in another timer includes some of the same work. Never sum
first/final, paint stages and elapsed presentation together. Independent
requests can overlap. For a UI, keep bounded per-tab counters in the browser
and let an optional subscriber read snapshots. Keep page identity independent
of the URL so that Reload and Back can be compared. Store samples off the
paint path. Space a history ring according to available RAM. A status window
can use these records later. This baseline supplies counters, a CLI and traces.

## Existing controls

The compiled-in inventory is in `profile.py:GROUPS`. Presence switches read
the **presence** of a variable. Unset them for control runs. A value of zero
still sets a presence switch. Numeric limits and paths take actual arguments.
Run variants in fresh processes and log the settings alongside each sample.

* **Timing** — `M15_PROFILE` enables aggregate CSS, layout, scroll, memory,
  rows and presentation details. `M16_PROFILE`, `M17_STATS`, `M35_SVG_PROFILE`
  add exclusive paint timing, text counts and SVG timing. `M21_LAYOUT_DIAG`
  and `M23_LAYOUT_TRACE=/path/to/output.tsv` retain box diagnostics.
* **Image and fetch scheduling** — `M18_DEFER_IMAGES`, `M25_EAGER_IMAGES`,
  `M27_EAGER_BACKGROUNDS`, `M30_EAGER_INTRINSIC`, `M34_CSS_SERIAL`.
  M35's historical A/B enables eager images. The cold baseline uses the
  normal deferred policy. Preserve the settings on both sides of an A/B.
* **CSS/layout** — `M19_CSS_BUDGET_KIB`, `M20_DOC_BUDGET_KIB`,
  `M20_NO_PRUNE`, `M22_NO_CQ`, `M23_NO_RATIO_CALC`, `M27_CACHE_UA`.
  Layout ablations can change the page. Match the frozen input hashes.
* **Drawing** — `M14_FULL_REDRAW`, `M16_CULL_MARGIN`, `M17_SLOW_TEXT`,
  `M21_NO_SVG`, `M28_LEGACY_PRESENT`, `M28_FULL_IMAGE_REDRAW`,
  `M35_FILTERED_IMAGES`, `M35_SVG_AA`. The live AA control is covered by
  M41. Vary one switch per run and report pixel changes with timing.
* **Cache** — `M33_CACHE_KIB` sets the upper budget, `M33_MEMINFO` supplies
  an alternate Linux memory sample file. The Back buffer competes with the
  row cache. Monitor retained bytes, cached rows, transfer rows and guest
  VmHWM together. A synthetic pressure run is separate from a small-RAM boot.

## Measurement archive

* M12–M27 contain the Dillo comparison, frozen inputs, old 486 replay,
  cold starts, WebP, input burst, scrolling, warm-link and host comparisons.
  [Period drivers](period/) preserve the supporting automation from the
  benchmark workspace. Use their original guest paths and historical discs
  for those controls. `period/reading35` resolves the shared M35 driver.
  The historical Dillo closure and old release executables are external inputs.
* M28 contains startup, controls, forms, cache, memory, stalled transfers and
  presentation parity. M35–M42 hold zoom, layout, CSS, SVG, gradients, shadow,
  coverage, damage and old/new paint bounds. Period scripts include cold and
  warm navigations, reverse scroll, bursts, scroll pressure, depth 8, profile
  zoom and the Acid2/Zen frame checks. Keep [the last M41/M42 trace](evidence/paint-comparison.log)
  beside the [M42 sample counts and timing protocol](../m42/README.md).
* M43 freezes architecture, offline inputs, real guest frames and cold
  scroll/zoom/page history. Record the binary and ISO checksums, ROM and
  emulator versions, boot state, URL fixture digest, viewport, color depth,
  CPU, RAM, swap, flags, network mode, action order, machine-clock duration
  and memory per trial. Report trial counts and preserve failures. Compare
  matched screenshots and reference mode before optimizing a stage.

For warm Dillo/Weststar trial results, use the archived benchmark driver and its
control disc. New integrations can link the same metrics to a typed observer
at document open, history restore, cascade, box layout, paint pass, cache
update and X11 flush. The legacy numeric hook names are intentionally stable.
