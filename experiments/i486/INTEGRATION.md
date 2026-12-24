# From experiment to maintainable source

## First working session

Use two checkouts, one for the measured control and one for extraction.
Save the original tag's **peeled commit** and the SHA-256 of each candidate.
A later source commit can produce identical payload bytes with a different
SOURCE_COMMIT. Tag and branch names alone are insufficient for a comparison.

```sh
git rev-parse HEAD
python3 experiments/i486/replay-baseline.py
cd experiments/i486/rust-renderer
cat m43/build.sh
sed -n '28,145p' m27/build-tuned.sh
cat m43/regressions.sh
cd ../../..
```

Use [M43's prerequisites and build](rust-renderer/m43/README.md#clean-rebuild)
in the clean control. The builder refuses tracked edits and existing out or
stele directories. A separate checkout avoids stale vendored changes.
Keep the original worktree around for A/B. The first deliverable in the
integration branch should be an inspectable assembled tree and a mapping
from each generated translation unit to its origin. Byte-identical output
is a useful proof when only adding capture steps. Once paths or compilation
units change, keep both binaries, explain any hash drift and verify behavior.

## Trace the actual program

Paths below are relative to [rust-renderer](rust-renderer/). Stele names the
Rust host, Weststar the C engine and the browser under test. The shell and
engine exchange document state, callbacks, input coordinates and pixel data
inside one process. The release uses i486-musl, x87 and software drawing.
The machine has no MMX or SSE. Keep the original compiler flags for parity.

| Question | First place to look | Ownership and traps |
|---|---|---|
| Which sources get compiled? | [M43 wrapper](rust-renderer/m43/build.sh), [M23 base](rust-renderer/m23/build.sh), [M27 final assembly](rust-renderer/m27/build-tuned.sh) | M23 --m25 prepares the base. M27 --reading adds the incremental and reading edits through M42. Read actual patch order. The directory m35 names the output family across later revisions. |
| Which boot environment? | [M43 control](rust-renderer/m43/README.md), [M44 kernel](rust-renderer/m44/kernel.sh), [CD](rust-renderer/m44/disc.sh), [init](rust-renderer/m44/init) | M43 starts at a shell. M44 boots the article from a read-only CD. Check kernel headers, payload hashes, RAM and emulator before comparing. |
| Where do the live counters come from? | [monitor startup](rust-renderer/m44/monitor-init), [timing parser](rust-renderer/m44/stats), [console mirror](rust-renderer/m44/monitor-vt.c) | The diagnostic CD reads the first navigation's M27 and M18 events. The plain CD samples memory and faults without the display. |
| Who owns a page? | [M13 ABI](rust-renderer/m13/README.md), [M14 session](rust-renderer/m14/session.rs), generated engine.c | One live C document owns styles, layout and paint state. Rust owns requests, decoded data, session and window. Audit callback lifetimes, copied bytes, release paths, failure and cancellation before adding tabs or threads. |
| Where is X11 behavior? | [shell assembly](rust-renderer/m28/patch-shell.py), [loop](rust-renderer/m28/x11-loop.rs), [input](rust-renderer/m28/x11-input.rs), [bands](rust-renderer/m28/x11-bands.rs) | Follow the address editor, navigation guard, status, pixmap, packing and input thread. Keep engine access serialized. Resize invalidates old coordinate systems. |
| Controls and navigation | [forms](rust-renderer/m28/x11-forms.rs), [scrollbars](rust-renderer/m28/x11-scrollbars.rs), [history](rust-renderer/m28/history-resources.rs), [lookahead](rust-renderer/m28/css-lookahead.rs) | Hit testing and focus belong to a committed document. Check redirects, failed submits, history state and cacheability before reusing resources. |
| Missing picture or stale row? | [image arrival](rust-renderer/m28/patch-progressive.py), [scroll reuse](rust-renderer/m28/patch-scroll-cache.py), [cache](rust-renderer/m28/render-cache.inc), [memory](rust-renderer/m28/render-memory.rs) | Track source bytes → dimensions → decoded pixels → invalidation → committed rows → server copy. Verify both the pending and the settled state. |
| Zoom or glyph issue? | [reading scale](rust-renderer/m35/patch-reading.py), [bitmap operations](rust-renderer/m35/bitmap-text.inc), [geometry](rust-renderer/m38/patch-geometry.py) | Check zoomed query evaluation and anchored relayout before changing raster math. The device pixel ratio and reading zoom are independent. |
| CSS or damage? | [conformance](rust-renderer/m36/README.md), [interaction](rust-renderer/m37/README.md), [AA and uploads](rust-renderer/m41/patch.py), [state bounds](rust-renderer/m42/patch.py) | Compare DOM and boxes, then reference repaint and final native pixels. Preserve clipping, alpha, old and new bounds and overlay order. |

### Extract in small steps

1. Inspect `out/m35` after building. Start with engine.c, css-generated.c,
   layout-generated.c, paint-profile.c and the included fragments.
   Trace earlier transformations with `git log -p -- <patch-file>` and
   `git log -S 'function_name' -- experiments/i486`. Some changes edit
   exact strings. A successful patch on a different upstream version can
   still miss the intended semantics.
2. Capture the Rust side **during** the M27 subshell in the experimental
   copy, after the final shell patch and before Cargo. It restores
   `stele/src/bin/m13.rs`, HTTP and vendor files on exit. Save their
   diffs relative to the pinned inputs, including the platform pixel and
   connection edits. Collect include paths, generated fonts, native archives,
   linker options and Cargo inputs at the same time. Preserve license headers,
   source pins and font provenance. Exclude objects and machine paths.
3. Prove the capture produces the same candidate before extracting modules.
   Migrate one boundary per change with a short parity report. Start with the
   build inputs, followed by the document/session ABI, resource callbacks,
   layout and paint, then event loop and presentation. Keep the experiment
   runnable until a clean native build can replace the patch chain.
4. Keep common CSS, layout, text, spans, caching and damage decisions portable.
   Put native packing, upload, backing store, events, elapsed clock and memory
   sampling behind the platform boundary. Measure X11 and fbdev separately.
   Win32 is a possible next port. Windows 3.1 and DOS still need feasibility
   work on address space, toolchain, event dispatch, fonts and transport.
   Start a port with a local static fixture and identical viewport. Avoid
   assuming a 32-bit flat address space or Linux /proc in the shared API.

## Verification ladder

* **Offline** — replay the tag's serial data before changing the adapter.
  Run `profile.py --check` on the candidate before counting on an A/B flag.
  Controls can alter pixels and memory usage. Preserve the
  [full switch list, units and event definitions](rust-renderer/m43/PROFILING.md).
* **Functional** — run [the exact CD gate](rust-renderer/m43/regressions.sh)
  as documented in M43. It uses Xvfb, loopback and QEMU i386 with a 486 CPU.
  Keep the digest checks before and after. [M24](../../.github/workflows/m24-nowrap.yml)
  also provides the reusable job for [M25](../../.github/workflows/m25-visible-images.yml).
  Check the reading artifact in M25. An incremental control passing alone
  leaves the disc untested. Keep X16 and X24 tests. A clean reference build
  can catch stale test directories and worktree files hidden by ignore rules.
* **Pixels** — targeted tests complement the gate. Run the dedicated
  [Acid2](rust-renderer/m36/test-acid2.py), [geometry](rust-renderer/m38/test-zoom.py),
  [inset](rust-renderer/m39/test-inset.py) and [gradient](rust-renderer/m40/test-gradients.py)
  fixtures after related changes. Read each driver's arguments first.
  The older M42 paired test needs M41 as a second binary. The
  [CD gate](rust-renderer/m43/regressions.sh) also supports candidate-only
  coverage. Save the first mismatching row, inputs, scroll, scale and mode.
* **Low memory** — compare [M44's plain runs](rust-renderer/m44/README.md#verification)
  at 16 and 32 MiB. Check the six settled frames, the Weststar PID's
  major faults and VmHWM, minimum MemAvailable and each input delay.
  Use [the diagnostic run](rust-renderer/m44/README.md#screenshot-cd)
  separately. QEMU timings cannot be converted to DX2-66 seconds.
* **Period hardware** — follow [M43 guest reproduction](rust-renderer/m43/README.md#guest-reproduction)
  for actual guest timing, 32 and 64 MiB. Keep the 16 MiB failure control
  for boot changes. Test both a real low-memory boot and controlled cache
  pressure. Use [the reading comparison](rust-renderer/m43/period/reading35/benchmark-86box.py)
  or [paint comparison](rust-renderer/m43/period/bounds42/guest-compare.py)
  when matching those historical workloads. The original V12 launcher is
  [here](rust-renderer/m27/period/warm.sh). For a fresh race verify both
  binaries, viewport, replay, launcher readiness and click trigger before
  collecting multiple paired runs. Report misses and timeouts alongside medians.

## Open engineering questions in priority order

1. **Long waits before readable text.** Instrument a held response, a
   local file and warm navigation separately. Tag document acquisition,
   stylesheet wait, cascade, layout, first meaningful band, final paint and
   late image settlement. Test with one slow visible image and scroll away.
   Measure time until an address edit appears during each stage. Keep
   document order, correct CSS, intrinsic sizes, error recovery and cancellation.
   Look for redundant selector work and unchanged reflow before more blit work.
2. **Cost of pointer state.** M42 leaves expensive matching and layout on
   the nose. Investigate proving that a change affects only paint before
   skipping layout. Include ancestor selectors, inherited color, generated
   boxes and a rule that changes dimensions. Compare against full invalidation.
   Exercise cancellation followed by scrolling and Back under pressure.
3. **Platform cost.** Separate row generation, comparison, RGB565 packing,
   server copy, transfer and display. Vary area and fragmentation. Recheck
   8-bit color allocation and fb0 setup with a standalone X client and browser
   on the same server. The launcher selects 16 bpp. Include the cold CD,
   window-manager resize, status visibility and the user's Pentium 100 case.
4. **Page profiler.** Keep schema 1 and the existing environment switches
   callable from scripts. First render saved JSONL on the host. Then feed the
   same typed events to an optional bounded status window. Record navigation
   ID, first band, complete frame, deferred assets, cascade/layout, text,
   SVG, rasterized rows, changed pixels, uploaded rectangles, cache eviction,
   preview hits and memory headroom. Show inclusive stages as overlaps.
   Preserve unknown events for forward compatibility. Keep host time separate
   from guest ticks. Use bounded counters or a ring, sample at idle and measure
   observer-on versus observer-off overhead. Chart drawing must stay out of
   paint callbacks. Hide raw URLs and form data. The graphs are future work.

For the next handoff append the change, reason, controls, evidence, rejected
alternatives and remaining uncertainty. A reproducible negative result saves
the next engineer from redoing the same experiment.
