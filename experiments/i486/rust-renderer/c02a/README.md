# C02a: targeted remediation of the C02 failures

Weststar stays the research platform. No Rust rewrite or dependency changes.
The untouched T01 renderer is built first. Temporary copies of the generated
W07e2/T01 sources receive anchor-checked patches, then three actual i486-musl
executables are linked: baseline, layout/text fixes, fixes plus lazy raster.

## Changes

* Grid container rows accept externally assigned definite content height
  from flex stretch. Grid stretching a nested non-subgrid flex/grid formatting
  context relays the resolved height through a second layout pass rather than
  merely changing the outline. Explicit item height, intrinsic keywords,
  alignment and auto margins are respected; subgrid relayout needs separate work.
* Bare fractional columns have auto minimums from single-track item contributions;
  minmax(0,fr) retains its explicit zero. Explicit item min-width and scrollable
  overflow suppress the automatic content minimum. Spanning flexible-track
  contributions and full Grid sizing are not implemented by this patch.
* Inline collector preserves computed 0px as an explicit size. Partial font
  descriptions merge only fields explicitly set. Variation-only attrs no longer
  reset the T01 font to its initialized default. The text ABI probe reproduces
  the old bug and verifies explicit zero/font changes with the fixed adapter.
* Metadata-only file-backed textures keep original dimensions without storing
  a decoded heap buffer. The paint adapter reads directly into a single cached
  file-backed plain OR filtered surface; changing source or filter evicts the
  previous cached surface. Existing 4 MiB per-image cap is retained; file-backed
  cache stores at most one such surface (not total process memory; temporary
  graphics sources/patterns/filters and non-file-backed buffers are separate).
  It can recover the 213 bottom illustration excluded by an aggregate cap.
  Oversize sprite and unsupported SVG/font sources remain unresolved. This is
  still a host-decoded offline replay, not shipping image decode or network.

## Acceptance & evidence

The C01 67 and C02 24 original scored cases plus controls are rerun unchanged
first in Firefox and both actual native engines; seven held-out cases and two
original raster-cache fixtures add coverage. Five unique 768x768 opaque source
images exceed the old 8 MiB aggregate store; all must render exact independent
solid rectangle oracles in the new 4 MiB single-surface cache. A shared-image
control must still pass. The third binary differs only in texture/cache/paint
adapter and runs the asset controls and identical four real HTML/CSS/asset
replays. Score real documents separately, not as normative pixel-perfect tests.

The gate reproduces baseline scores, verifies all six C02 known defects resolve,
no previous pass regresses, and checks the cache pressure and reuse controls.
Failures preserve evidence. Host QEMU sampled high-water RSS is comparative
only (not actual 486 RSS), and time is not real hardware latency. Binary sizes
are stripped actual executables. No claim of compatibility with the broader
document web follows from passing this small suite.

See artifact c02a-remediation: summary.md, results.json, results.csv, index.html
and individual captures and logs. No third-party source replay bytes are uploaded.
