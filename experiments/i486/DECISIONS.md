# Why the browser looks like this

The user's 86Box sessions exposed costs that a modern host hides. A blank
window during a minute of console output, lost input during paint, a flash
while scrolling and a network trip on Back all matter even if the final
screenshot is perfect. The aim was to borrow incremental presentation from
Dillo while keeping Weststar's author styles, images and layout. A test page
is a witness to general behavior. Never detect its URL, selectors or assets
to substitute a layout. Keep a slow reference mode for each shortcut.

## From feasibility to an interactive browser

* [W series](README.md) isolated graphics, Lexbor and memory costs.
  [Hybrid](hybrid/README.md) connected an external worker to the shell.
  Launching a worker per hit or frame repeated too much work.
  [M04b](rust-renderer/m04b/README.md) records the low-memory scroll stalls
  and the limits of diagnosing them from the watchdog. [M07](rust-renderer/m07/README.md)
  separates OS requirements from allocations. [M09](rust-renderer/m09/README.md)
  through [M11](rust-renderer/m11/README.md) attack per-element CSS overhead.
  Retain the measurements and sparse representations when extracting the code.
* [M13](rust-renderer/m13/README.md) links Stele and the actual C engine
  into one static process. One document lives across paints, so scrolling
  can reuse the DOM, cascade and boxes. Retaining every decoded page would
  cost too much. Store a bounded representation for history instead.
* [M14](rust-renderer/m14/README.md) through [M18](rust-renderer/m18/README.md)
  separated scrolling from relayout, profiled strips, accelerated bitmap
  glyphs and made the first useful band visible. A completed RAM surface,
  an upload, readable words and the last visible change are different events.
  A uniform band can still leave the window looking blank.
* [M19](rust-renderer/m19/README.md) through [M24](rust-renderer/m24/README.md)
  confronted real stylesheet graphs. A 200 response could still exceed
  the document budget. Silently dropping the big sheets made tests fast
  and pages wrong. Keep explicit budgets, safe pruning, correct relative
  resolution and import order. Check static SVG, container queries, ratios,
  calc and whitespace on real fixtures with scripting off in the reference.
  [M20](rust-renderer/m20/README.md) and [M22](rust-renderer/m22/README.md)
  explain how apparently missing content was diagnosed.
* [M25](rust-renderer/m25/README.md) through [M27](rust-renderer/m27/README.md)
  put visible images first, optimized the first band and hot C files,
  cached built-in CSS and added WebP. Animated WebP shows frame one.
  Validate malformed, oversized, mislabelled and alpha cases alongside PNG.

## The comparison that changed the priorities

On the [cold comparison CD](measurements/comparison.md), M26 showed
readable Wikipedia text at 39.0 s and its last sampled redraw at 47.3 s.
Dillo took 55.0 and 72.4 s. Both paid startup costs. The
[warm runs and failed variants](measurements/warm-comparison.md) removed
startup by clicking a fully painted launcher in a running process on
the same DX2-66. The V12 first-readable samples were as follows.

| Frozen destination | Dillo (s) | Weststar (s) |
|---|---:|---:|
| Simple | 1.593 | 2.125 |
| Wikipedia i486 | 16.440 | 23.339 |
| CSS Zen Garden 214 | 2.652 | 3.720 |
| Flex/grid | 1.340 | 1.870 |

Dillo led all four. V13's intrinsic-size experiment delayed Wikipedia's
last redraw from 33.943 to 39.769 s despite matching pixels. The initial
recommendation stayed at V12. Later work changed scheduling, caching and
layout. The M43 800×600 local CD and this 800×480 loopback replay differ
in viewport, launch state, timing boundaries and content delivery. A win
for the current browser still needs a matched pair. Compare each page's
own readable text and settled frame, show screenshots and record unfinished
renders. A faster sparse layout can hide missing work. Netscape was explored
as a period reference. There is no verified Navigator result in this baseline.

## Interaction and memory

[M28 and its follow-ups](rust-renderer/m28/README.md) implement these
policies together. Preserve the ordering when changing the event loop.

1. Map the window with a status message, let the WM settle and lay out once
   at the intended size. Chrome owns address edits even during page work.
   Accept one navigation at a time, release the guard on success or error.
   Long synchronous phases can still delay document actions. Test a stalled
   response with Ctrl+L, editing and repeated submissions.
2. Fetch HTML and required styles, lay out and show the first styled content.
   Let visible images fill holes. Intrinsic dimensions can cause reflow.
   Invalidate dependent effects and update hit testing when geometry changes.
   Overlap a bounded stylesheet lookahead when RAM permits and apply results
   in source order. A slow earlier sheet must retain its cascade position.
3. Input can supersede **any** paint. Check for cancellation at box or band
   boundaries. Keep completed compatible rows. Stage scrolls in the X pixmap
   and publish a coherent frame. Showing every half-finished replacement
   caused flicker on fast machines. Cover startup, exposure, resize, delayed
   images, reverse scroll and bursts. An interrupted upload invalidates
   assumptions about backing pixels.
4. Preserve nearby clean rows in document space, including image-bearing
   rows once their dependencies settle. A jump back should be cheap. A
   different horizontal origin, layout, viewport-dependent effect or paint
   mode can invalidate the result. The visible preview and 32-row cache
   share up to 1/24 of RAM, capped at 8 MiB. Evict distant cold rows first
   and shed offscreen pixels under pressure. X server storage also costs RAM.
5. A saved screen alone forced another download. Keep eligible HTML,
   stylesheets and encoded images for adjacent history under a separate
   adaptive 8 MiB ceiling. Prefer HTML and CSS. Respect no-store, refetch
   misses, reload explicitly and restore offsets when previews are gone.
   Check request counts with the server unavailable as well as screenshot
   parity. Test [forced pressure and recovery](rust-renderer/m28/test-render-memory.py).
6. Keep both scroll axes conditional, preserve nested overflow, focus,
   typed values, password masking and plain GET/URL-encoded POST.
   Exercise Tab, Shift+Tab, Enter, Alt+Left/Right, F5, Shift+wheel and
   dragging. The allocation guard still constrains very large windows.
   Chromium parity, unrestricted browsing and arbitrary form encodings
   were outside the demonstrated workload.

## Reading zoom and CSS

[The V25 comparison](rust-renderer/m35/README.md) identified a whole-page
transform that defeated the bitmap glyph and line-culling paths. At 125%
Wikipedia zoom completion went from 30.24 to 19.55 s and Page Down from
17.64 to 3.56 s. SVG completion went from 16.79 to 12.98 s. The historical
A/B used eager images. Repeat with those settings when reproducing it.

* Ctrl+Plus/Minus, Ctrl+wheel and Ctrl+0 change reading size. Scaling only
  the default font left photos and fixed boxes behind. Scale authored
  absolute dimensions once, propagate inherited and relative sizes, and
  evaluate size queries in reading coordinates. Track a fragment, visible
  text byte or fractional image position through reflow. A percentage of
  document height sent readers to unrelated content. Keep the same anchor
  under 100 → 125 → 150 → 100, including late images and fixed headers.
* Use clipped bitmap glyph spans for ordinary styles, integer stepping
  for eligible axis-aligned images and pixel-center SVG scan conversion.
  Reduced photos can alias and tiny curves lose detail. Keep alpha,
  clipping, gradients, transformed samples and vector fallbacks. The AA
  button changes eligible CSS edge coverage. The SVG switch is separate.
  Disabling every raster operation would also discard legitimate effects.
* [Acid2](rust-renderer/m36/README.md) uses the original fixture and offline
  reference. [M37](rust-renderer/m37/README.md) implements hit-tested hover
  and viewport overflow rules. Test unrelated links and layout-changing
  hover. Preserve root/body propagation, fragment jumps and nested scrolling.
  Passing the face is evidence for those cases only.
* Zen Garden 214 at 800×600 and 50% selects the wide layout. [M38](rust-renderer/m38/README.md)
  fixed unscaled geometry, including top offsets. The apparent extra header
  padding came from a [clipped stroke standing in for a blurred inset shadow](rust-renderer/m39/README.md).
  Changing columns or editing the stylesheet would conceal both bugs.
  Omitting a gradient saved about 3.6 s in diagnosis. [M40](rust-renderer/m40/README.md)
  keeps it and reuses a sampled row when the mapping permits. Test the
  transition on both sides of the breakpoint and at large native sizes.

## Where a pixel comparison pays

[M41](rust-renderer/m41/README.md) compares against the committed RGB view
during packing and sends narrow changed spans. This saves transfers after
rasterization. [M42](rust-renderer/m42/README.md) also avoids CPU work by
bounding paint with the union of old and new affected subjects, descendants
and generated content, aligned to the original bands. Native focus includes
both fields. CSS cascade and layout still run for hover. Preserve the full
fallback for unsafe effects, geometry changes and unsettled assets.

Across [ten paired guest frames](rust-renderer/m43/evidence/paint-comparison.log)
nose enter/leave averaged 1,765 → 1,023 ms and native focus 1,223 → 323 ms.
The nose repainted 128 of 434 rows and uploaded the same 288 pixels. All
pairs matched. A per-pixel scan of the entire window before painting would
still cost a pass. First bound work cheaply, then compare while packing when
the old view is trustworthy. Keep raster rows, uploaded pixels and visible
latency as three separate measurements.

## Lower resident memory can still mean more waiting

[M43](rust-renderer/m43/README.md) could not start the browser at 16 MiB.
The original kernel's lowest load address is the first byte beyond 16 MiB.
[M44](rust-renderer/m44/README.md) kept the browser,
document, images and viewport fixed while changing the boot environment.
It removed the initrd and used a 1 MiB kernel base. The two M44 RAM sizes
ran under the same QEMU configuration. Use M43 for the held-clock DX2 control.

On the smaller guest, the peak sampled resident high-water mark fell while
major faults rose from 46 to 39,632. The first Page Down took over ten
seconds despite matching pixels. Linux can discard clean file-backed pages
and fault them back in with swap disabled. Compare anonymous and file-backed
RSS, faults, available memory and input latency together. The traces do
not attribute every fault to a specific file or measure physical CD reads.

Two st windows exhausted the 16 MiB guest. The [diagnostic build](rust-renderer/m44/monitor-init)
instead mirrors two virtual consoles at that size. It also changes memory
and read-ahead settings after navigation. Keep the plain CD as the control
for scroll tests. The diagnostic display covers one navigation and leaves
the general page profiler open.
