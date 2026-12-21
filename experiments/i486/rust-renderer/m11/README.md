# M11 — empty selector collection headers

M10 located the 10 MiB wall in CSS cascade (11 MiB in layout), not
paint or network. M09's first Wiki cascade interval peaked at 3,148,285
tracked bytes; at cascade return 2,744,484 remained, then 1,395,314
after stylesheet/cache release. A site associated with stylesheet
parse held 8,193 requests of 28 bytes at cascade return. Source audit
shows every compound eagerly constructs four collection headers, even
with no class, attribute, or pseudo-class. This is a bounded first
candidate; the allocation site alone does not prove every one is empty.

## Representation
Keep valid, correctly typed, immutable empty collection headers (one
of each of the four kinds) in single-threaded generated M11 CSS.
Detach into an independently owned collection on the first append;
free only privately owned collections. All selector contents, matching,
specificity, order, incremental read API, and style reuse are unchanged.
Do not apply this to upstream multi-threaded parsing without separate
review. Four small headers remain allocated until worker exit.

## Attribution
Both separately compiled profiled siblings maintain live compound and
nonempty-field counts with real header request sizes obtained through
M05's allocation lookup. Report exact requested header ownership at the
existing profiler checkpoints, and full allocation-site tables at
stylesheet_parse, cascade, after_author, after_css, release and output.
The symbol report is a nearest text symbol for the return PC, not an
inlined call tree. Independent interval peak counters are not full site
snapshots at the exact peak instant. Profile-only bookkeeping is never
used to infer constrained-guest RSS.

## Gates
- Rebuild and hash exact M09 plain control and the unchanged PID1;
  compare M10 marker control to its same-build binary.
- Real parser probes for shared empties, copy-before-append, nested
  selectors, invalid parse cleanup and independent ownership.
- Nine cases x nine frames on plain, marker, and profiled siblings at
  128 MiB; 229 offline replay sessions, 981 exact frames (same M09 suite).
- Profile live-site/origin totals reconcile exactly; header census
  topology and tracked header sizes match control.
- Separate cold boots at 12, 11, and 10 MiB, with two 10 MiB trials for
  each plain/marked control and candidate. All blank cases and all 12
  MiB cases must complete. Only explicit 10/11 MiB Wiki timeout/OOM with
  valid boot, trace prefix if marked, and matching partial frames counts
  as resource evidence.
- Report separately whether Wiki cascade-return header savings >=96 KiB
  and cascade interval peak savings >=64 KiB. These are exploratory
  thresholds, not data-integrity gates; a valid negative experiment
  is useful. Do not claim new RAM floor without successful cold runs.

No new layout algorithm, CSS truncation, or loss of off-screen content.
