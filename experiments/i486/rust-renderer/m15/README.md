# M15 — localized paint damage, with the M14 binary as reference

M14 passed exact pixel tests, but globally rejected all scroll reuse if any
computed style used opacity, shadows, filters, fixed/sticky or other effects.
The frozen Wikipedia replay uses search control shadows, opacity on controls
and icon filters, whereas Zen #214 has locally attached fixed backgrounds.
Do not delete CSS effects to win the test.

M15 inspects the actual layout tree, including generated-content styles,
inline attrs and atomics. Known bounded effects (opacity, shadows, color-only
filters, fixed backgrounds on non-root boxes) reserve document-space vertical
ink spans. Reuse overlapping rows, invalidate full reference 128-row bands
intersecting these spans, and repaint only the entering strip outside those
bands. Fixed/sticky boxes, canvas fixed backgrounds, transforms, masks, unknown
filters, unbounded groups and index overflow remain full-redraw fallbacks.
A no-op scroll can skip painting even for such pages because this experiment
has no running script or animation. Keep the bounded risk index in the document
object (about 2 KiB), not a second viewport or full-document bitmap. Conservative
bounds and renderer-specific behavior are experimental until the exact gates
pass; arbitrary pages are not proven by finite tests.

Retain the M14 fetch/HTML/CSS logic, M13A2 bitmap font assets, M11 retained
engine and pinned Rust shell. The only shell change is a diagnostic longer
replay command, with 1/31/127/128/129-pixel offsets, jumps, and deep-page scrolls.
Compare the new executable with the old static M14 full-redraw executable
for every first and scroll frame on 14 fixtures. Compare M15 forced full and
incremental on four deeper/boundary traces. Require actual median row reduction
for Wikipedia and conservative lossless fallback for unsafe fixtures. Measure
exact pixel differences, retain diff screenshots even on failure. Timings are
observations rather than flaky CI thresholds. Optional M15_PROFILE records
memmove/damage work, surface setup, ns_paint, RGB packing and cleanup time.
The window still composes/presents the complete viewport; no claimed physical
486 timing or speedup until that is independently measured. SVG and typography
remain unchanged; investigate lightweight SVG support as a separate gate.
