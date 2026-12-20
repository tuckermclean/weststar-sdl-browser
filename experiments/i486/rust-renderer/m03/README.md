# M03 — CSS property vector sharing (experimental offline worker)

M02 located much of Wikipedia's live heap in stylesheet parsing and cascade,
including approximately 2.82 MiB in style allocations after layout. This
experiment attacks the large per-node array, not CSS support or DOM/layout
conformance. No upstream source or existing workflow changes.

Weststar already has a cascade sharing cache. On a cache hit it clones the
style, including its entire fixed-size property array and recursive pseudo
styles. Full-style interning is unsafe here: layout sometimes compares style
pointers as identities. M03 retains a separately allocated shell for each
style, including its display metadata, variables, pseudo shells, share ID,
mutation generation and lifetime refcount. Only the dense property-pointer
vector is shared on the existing engine cache's proven hit path. Vectors own
one reference to each value; detach-before-write makes the vector private
and increments its values' refs, then the existing value COW handles mutation.
The display:contents/replaced and scripted-noscript adjustments detach before
modifying their property slot. The speculative empty allocation before the
share lookup is removed. Intermediate pooled shells are small; released
vectors are returned to the allocator. This is not general semantic style
interning or sparse CSS storage. The metric counts the distinct actually
allocated vectors, not every theoretically mergeable style.

The altered ns_style ABI is used only in the generated offline tree. All
document and layout/paint/text consumer objects are rebuilt. The ordinary
candidate is separate from the candidate with M02 RSS checkpoints and M03
style counts. Dynamic DOM, script, animations and incremental restyle are not
supported test targets; direct external mutations of shared style vectors
must be addressed before considering a live browser. Existing one-shot
stylesheet release points are deliberately unchanged: earlier release,
sparse storage and layout array optimization are separate experiments.

## Gates and evidence

* Same C02a control executable; i486-musl static ELF32; no GUI, shaping,
  fontconfig or other prohibited libraries added.
* Actual CSS probe: shared property/pseudo vectors but distinct shells;
  inherited custom property differences, display:contents, per-node
  font-size COW; existing W03 specificity/media probe.
* Seven previous replay cases plus two original repeated/edge fixtures.
  Compare four workers in real 128 MiB swapless emulated 486 Linux;
  guest CRC32, output size, CSS request count, document height and exit.
  Record process high-water RSS, stage RSS, style vector/shell accounting,
  stripped binary sizes. Compare ordinary binaries for primary RSS.
* Whole unchanged C02a test/reference corpus, including WPT sources pinned
  at the previous commit: compare complete framebuffer bytes, READY header
  and requested CSS sequence, with a restricted no-network runner. It is a
  nonregression oracle against the existing engine, not a new Firefox score.
* Rerun blank/Wikipedia with ordinary control and candidate at 16 MiB.
  A failed low-RAM run is reported, not treated as a pixel or memory-accounting
  failure. A timeout is not proof of OOM. A passed run proves only this replay.
* Actual savings and speed are results (not hardcoded success targets). The
  repeated specimen must exercise sharing and all correctness checks must pass.

No claim of actual silicon timing, broad web conformance, 8 MiB browser
support, or shipping readiness. The asset replays still use host-predecoded
images and pinned local CSS. Raw third-party replay inputs are not uploaded.
Artifact: m03-style-sharing.
