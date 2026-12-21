# M14 — stylesheet correctness and incremental scrolling

Typography and Google navigation are accepted by the user based on M13A2.
Leave that successful build and font assets intact. In the experimental C
browser adapter every sheet containing the substring `@import` was discarded,
even comments, and external CSS assets were resolved against the HTML URL
rather than the stylesheet response URL. Reuse the retained CSS parser's
import metadata and URL resolver, lazy author declarations, media predicates,
layer handling, bounded recursion and fetch counts, cycle detection, CSS
byte caps, and source order. Missing imports must not discard parent rules.
Redirect-relative assets use the actual response URL carried over the ABI.
This does not implement web fonts; layer ordering involving layers declared
before imports, HTML base elements, alternate sheets, redirects outside the
trusted network model and other CSS corner cases are not fully validated.

Reuse the *existing* RGB viewport when modest integer scrolling occurs;
memmove overlapping pixels and repaint only the newly exposed scanlines.
Large jumps, new documents, resize and fixed/sticky/viewport-dependent or
potentially troublesome compositing effects fall back to full repaint. No
additional viewport cache. The shell still composes and presents the whole
window; this gate is specifically for the C paint step. `M14_FULL_REDRAW=1`
forces the same candidate to repaint the entire viewport for comparison.

Red/green tests compare the old executable with the new one for nested imports,
failed imports, cycles, inline imports, media filtering, cascade order,
redirect-relative PNG loads, and comment false positives. Compare every pixel
against the candidate's full-redraw output on scroll down/up, jump and no-op,
including fixed/sticky/background-fixed cases, Wiki, Zen #214 and flex/grid.
Record rows repainted and wall-clock paint duration (QEMU user mode is NOT
historical 486 timing). Keep outputs including screenshots. Audit static ELF
and compare old/new sizes.

Expand coverage to original, non-flattened Zen Garden CSS/encoded assets from
the official source repo and the captured Zen Garden document. Retain source
revision and hashes; external assets (including web fonts) are unavailable in
the isolated replay. This is a diagnostic sweep, not a claim of pass based
on exit zero; compare screenshots and request logs. No historical 486 speed
claim until system timing is measured on the same emulated hardware.
