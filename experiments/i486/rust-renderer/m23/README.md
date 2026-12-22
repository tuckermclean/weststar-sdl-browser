# M23 — diagnose which real page element causes excessive layout height

M22 passed both CSS fixtures and made the duplicate repository navigation
labels disappear; all six fit. Static ELF size was unchanged at 2,677,092
bytes, and four frozen fixtures were pixel-identical. The Homepage still
computed a 47,600px main box versus Chromium's 11,517px. Between its late
testimonial heading and community footer, approximately 38,000px of flow
appeared in the M21 diagnostics.

The public site's footer grid calculates its aspect ratio from unitless
custom properties, e.g. `calc(1294 / 6 * 6) / calc(392 / 4 * 4)`.
The M11 CSS parser's <ratio> branch accepts raw doubles only. A local
native probe of that actual translation unit rejected both arithmetic
forms; the new typed math operand parser accepts them (and rejects
`calc(10px) / 1`). No GitHub-specific rule, animation, font or image
feature has been added.

M22 also incurred a 3rd cascade/layout pass on the homepage. Horizontal
inline-size containers do not expose their block dimension to size queries;
normalize this irrelevant height in the query map, but preserve both
dimensions for size and vertical containers. Fixtures must show the
same pixels with 2 passes instead of 3 where only block extent changes,
and retain full-size container height queries.

For actual root-cause analysis, M23 emits opt-in principal-element geometry
TSVs (no document text, link targets or form values) and obtains equivalent
DOMSnapshot geometry and computed styles in the independent JS-disabled
Chromium reference. Compare by element-only path and unique class/id
fallback. Chromium scrollbars are hidden to match the actual 800 CSS px
viewport; the independent captures are the same public URLs but not a
byte-identical replay. Ranked differences include local descendants as
well as inflated ancestors. The homepage is also captured with only the
math-ratio change disabled, testing its causal contribution. No claim
that it explains the entire 4x excess until actual results arrive.

CI uses a static i486 ELF, identical M12 corpus, typed numeric versus
computed aspect-ratio pixel fixtures (including grid and custom properties),
invalid unit-bearing operands, a scoped convergence test, and direct
live comparisons. Timing with diagnostic traces is not a period CPU
benchmark. Any change to performance requires measurement on the
actual target and without diagnostic logging.
