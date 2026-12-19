# C01: modern static-web conformance baseline

Goal: find the limits of static HTML/CSS on i486/Pentium, not emulate a
period browser. Keep the already-proven T01 and R00b workers and pinned Stele
unchanged. All native binaries use the same i486-musl build/audits as T01,
under QEMU user-mode `-cpu 486` with no network. Firefox is the host
reference, with page JavaScript disabled and loopback-only resource access.

## Corpus
69 test/reference pairs (138 documents): 55 scored original diagnostic
cases, 12 scored unmodified WPT HTML-to-HTML reftests at the pinned revision
in wpt.json, and 2 positive/negative harness controls. WPT is sparse-checked
out from its official repository, not modified or vendored. Each selected
path, reference path and source content hash is recorded. We intentionally
exclude XML/XHTML, scripts, Ahem/webfonts, testharness.js, delayed reftests
and resource-dependent WPT cases from this initial subset. Original
fixtures probe HTML parsing, cascade, box/inline/float/table, positioning,
flex, grid, responsive lengths/conditions and painting. The one linked
CSS fixture uses the existing worker's local stylesheet protocol.

## Scoring
* Original geometry cases use exact independent raster oracles constructed
  from ordered integer rectangles, NOT a screenshot of Firefox. Firefox
  must validate both the test and reference against the oracle. Native
  test output must exactly match the oracle; native reference errors are
  separately visible in the results, even if the feature passes.
* Text pairs and WPT reference pairs compare screenshots from the **same
  engine**, not across differing fonts. Text must independently paint ink;
  the WPT references must have sufficient exact green pixels. Negative
  comparisons for visibly different family/weight guard against false
  equivalence. A pair can still share an untested defect; these are narrow
  behavioral probes, not official comprehensive WPT runs.
* Firefox validates all cases before they are counted for native engines.
  Invalid fixtures are listed and excluded, never credited as passes.
* Render errors (including timeouts), reference errors and pixel mismatches
  are recorded separately. CI passes on a complete, trustworthy harness,
  not on a minimum renderer pass rate: the positive and negative controls
  must pass for each engine, all attempted results must be present and at
  least 85% of scored fixtures must be Firefox-validated.
* See summary.md, individual results.csv/JSON, native logs, and index.html
  showing actual test/reference screenshots. Times are host/QEMU elapsed
  only, not performance/guest-memory proof.

T01 font generation still uses host FreeType only. C01 does not modify
renderer code or conduct the separate native-hinting/FreeType experiment.
