# M13A2 — browser fallbacks and native bitmap font A/B

User feedback: the current typography is poor, and Google exits unexpectedly.
The precise Google failure is not yet verified. The retained layout inherited
abort-on-unsupported-feature boundaries from the offline renderer. Reproduce
one real fatal boundary with inline SVG in the exact last successful binary,
then require the browser variants render content after it, report the omitted
feature and navigate to another page in the same process. Use the Rust URL
resolver, preserve no-JS, treat unsupported SVG/MathML/media as explicit
placeholders/omissions rather than fake successes. The C engine is still not
a sandbox and other bugs can abort. Original fail-fast M11 remains unchanged.

Font A/B uses the same robust browser adapter, with either M11's text metrics
(control) or existing X.Org Helvetica and Times bitmap faces (candidate).
Use packaged PCF files at 75/100 dpi. PCF-to-BDF and atlas packing are lossless
format conversions for selected codepoints; no scalable font rasterization,
no antialiasing, no new drawn font assets, no runtime font stack. Native
bold and italic faces, nearest strike in small sizes, integer-only scale for
large display type, pixel-snapped glyph origins, consistent native advances,
ascent and descent. Monospace unchanged. Use the source's missing-glyph
fallback when a chosen strike doesn't cover an existing T01 codepoint.
A future CD can ship ordinary bitmap assets separately; this experiment
embeds the selected strikes so we can price their impact on the existing
single static binary.

Keep original M13 synthetic color / fetch / scroll / pixel parity gate for
the robust control. For the bitmap sibling the typography intentionally
changes, so run the same functional tests and assert the inline-CSS fixture
differs, record screenshots and compare real pages. Do not claim improved
fidelity purely from different pixels. Audit static i486 ELF files and actual
binary sizes. Record font provenance and licenses. User-mode QEMU timing is
not historical 486 timing.

No changes to the successful M13A workflow or Stele main. CD boot/86Box remain
separate after this quality/stability gate.
