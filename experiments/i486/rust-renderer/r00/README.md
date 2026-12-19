# R00 — real-web gallery, before the Rust rewrite

Baseline branch from successful S01 (bb71e46). No change to Stele, Weststar or
Southstar upstream projects. Reference: host Playwright Firefox, JS disabled;
native Stele pinned at b6c7f8b and W07e2/H01 Weststar worker, executed via
qemu-i386 -cpu 486. Existing renderer/layout code; no replacement painter.
The forthcoming compact Rust engine is intentionally NOT shown until it exists.

Capture: Wikipedia Intel 80486 and HTML, ten Zen Garden designs, Hacker News,
and the Gutenberg Alice text, plus an independent geometry/paint smoke. First
capture is a live fetch, then bundle the exact transformed input for replay
with source URL, timestamps, response hashes, stylesheet hashes, and omissions.
Retain the run artifact as the immutable fixture version or locally archive it.
A new live capture is a different version, not an automatic golden update.
Wikipedia contributors: article source and history at URL, CC BY-SA terms
https://en.wikipedia.org/wiki/Wikipedia:Copyrights. CSS Zen Garden original
CSS and markup attributed by source, with separate graphic copyrights:
https://csszengarden.com/pages/faq/. Do not republish or reuse graphic assets.
No remote images or webfonts are downloaded into the corpus. HTML script and
active media removed; external image references, CSS URL tokens, @imports and
oversize resources omitted. Relative CSS is localized. Large HTML may lose
trailing content blocks under the worker's current 256 KiB limit. Capture
manifests record the exact changes and failed resources. This is therefore a
**real HTML/CSS replay with an intentionally asset-free profile**, not a claim
of complete live-site support. Missing images and fonts are not expected to
match real live pages. Restricted/unsupported inputs or failed fetches are
reported. The raw HTML downloaded from the origin is not archived.

All three render the same snapshot at 800x480, with ordinary default styles
and font differences. Reference uses a loopback-only HTTP server; the native
engines run in an offline read-only Docker container with no host secrets
or external network, memory/pid/CPU caps, and only the replay and binaries
mounted read-only plus a writable output directory. These engines are
experimental, not suitable for arbitrary hostile web pages outside isolation.

CI publishes gallery/index.html, gallery/gallery.png, per-page original
800x480 screenshots, contact sheets, failure logs, source provenance, and
exact fixture bytes. Uniform/incorrectly sized output is a failed observation.
Gate the harness on independent colored rectangles in all engines and
capture/reference render of at least one Wikipedia and one Zen Garden
page. Compatibility failures on real pages are useful baseline evidence.
A successful run does not mean CSS compliance. RGB error is only diagnostic
because fonts and defaults differ. Native elapsed times are host QEMU
user-mode measurements, not clock-accurate 486 timing or guest RSS; H02/S01
remain the memory benchmarks. R00 deliberately does not introduce 8 MiB
guest benchmarks for each real page until the replay captures are stable.

## Replay an archived bundle

Run reference.py against corpus/ and a fresh gallery/ output after installing
requirements and Playwright Firefox. Run native.py in the isolated container
with the same corpus and pinned static binaries, then gallery.py. Never silently
refetch fixtures in a regression replay. Preserve binary digests and the
browser version alongside the gallery. 640 and 1024 viewport coverage is
future work; Stele's headless width and Weststar limits currently favor 800.

Next: R01 compare Southstar HTML5 + compact arena DOM against S01; R02 cascade
(port small Weststar concepts with explicit Rust representation), R03 layout,
R04 Protolith/display list, R05 Stele shell. Re-run this gallery on each
render-capable milestone, plus independent Acid and exact-pixel fixtures.
