# C02 — compositional conformance and localizing defects

**Decision:** keep the existing stripped Weststar T01 renderer as the research
platform. No Rust rewrite, no production layout edits, no added target libraries.
C01 demonstrated basic isolated coverage (62/67 for T01). Composition and actual
documents are the next questions, not language choice.

## Experiment

* 24 original fixtures plus two harness controls. Nested flex/grid, automatic
  intrinsic minimums, collapsed tracks, floats/flow-root, tables in grid,
  absolute positioning/clipping/stacking, pseudo-elements, conditional custom
  properties and inline inheritance. Geometry is checked against independently
  specified pixel rectangles; text against same-engine reference pairs.
* 4 real snapshot attempts: Wikipedia Intel 80486 and official pinned CSS Zen
  Garden designs 213/214/218 with actual available CSS/images/fonts. The existing
  bounded host snapshot and raster-cache pipeline is unchanged. Live capture
  failures remain visible. No raw third-party asset redistribution.
* Same T01 worker, same font atlas, same static i486-musl flags. Separate trace
  binary injects a read-only diagnostic call after layout and before transient
  release; writes only to stderr. It must produce byte-identical RGB captures
  to the baseline wherever the baseline renders. The trace binary is not a
  shipping footprint candidate.
* Firefox automation captures CSSOM and viewport rects with page-authored JS
  disabled and external requests blocked. Weststar emits computed style storage
  and the first layout box (otherwise approximate inline union), for up to 128
  DOM IDs, preserving raw values. Duplicate IDs are not joined. Compare only
  selected unambiguous keyword/numeric values; CSSOM used widths and track
  sizes are not interchangeable with internal computed values. A 1px geometry
  tolerance is for triage, not the independent pixel oracle. Fragmented and
  inline geometry isn't treated as directly comparable. Differences are
  hypotheses, not proven causes; matching tracked boxes doesn't prove painting
  is defective. Transforms, pseudo-element boxes without IDs, text metrics,
  and missing style values may require further instrumentation.
* Acceptance checks complete attempts, functioning controls, calibrated box
  coordinates, unchanged renders under instrumentation, at least 85% fixture
  validation and real pinned Zen trace evidence. Renderer failures don't fail
  CI; missing evidence does. Real screenshot pixel differences are not a
  normative conformance score. Host timing is not hardware performance.

Output: `c02-composition`, especially `index.html`, `summary.md`,
`results.json`, `results.csv`, per-page screenshots and trace logs.

## Next decision after C02

Inspect the concrete divergences and reduce the worst real-document defects
to minimal tests. Build C03's broader held-out document corpus and C04 cost
measurements before deciding whether any rewrite is justified. No Rust work
until the behavior contract is demonstrably useful for contemporary static
documents and costs have been measured.
