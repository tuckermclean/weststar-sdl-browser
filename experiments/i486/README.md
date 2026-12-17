# i486-musl experiment

Isolated from upstream main. First milestone: build genuine Weststar gfx and pinned Lexbor as static i486-musl executables with no SDL/font libraries/JS. This is NOT the full document engine; no CSS cascade, browser layout or text rendering in these probes. PNG serialization is omitted from a disposable copy of gfx-surface.c, not upstream source.

Next milestone: isolate the actual document layout/paint closure, replace ns_pango_* with bounded bitmap metrics and glyph painting, replace SDL platform services, and compile out QuickJS (not a runtime preference). Do not claim a browser build until it renders actual HTML/CSS with these dependencies removed.

CI uses Stele's pinned Monolith builder, checks ELF32/no interpreter/no DT_NEEDED, link maps and unstripped symbols, sizes, and runs qemu-i386 -cpu 486. QEMU user-mode does not measure real target RAM or timing. Full guest and real hardware measurements remain outstanding. GPL-3.0-or-later; preserve upstream attribution.

## W02 / W03

Compile the original Weststar DOM, Lexbor adapter, nscore, CSS syntax, media, calculation, property syntax, cascade and supporting HTML/XML/date code, without patching those sources. W02 checks the real DOM including implied paragraph closure, entity decoding, id lookup, and scripting-disabled noscript parsing. W03 asserts actual computed values for child and adjacent sibling selectors, specificity, !important and media query changes. These local-only probes use a single-threaded POSIX shim for clocks/environment, reject calls into URL or JS-regex services, and advertise no image support. They do not establish font, layout, paint, network, memory, or performance compatibility. New build or link failures must be investigated, not hidden by generic stubs. The 2 MB ceiling is reported for these new diagnostic binaries, not yet used as a failure gate. W01 remains independently gated.


## W04a — bitmap text, first increment

A separate backend implements a subset of the real nstext.h public API,
using Protolith's pinned 8x16 ASCII/Latin-1 glyphs and Weststar gfx.
No font libraries, no SDL, no JS. Real metrics, explicit lines, fixed-cell
word/character wrap, UTF-8 byte offsets, context/layout ownership, line
iteration, regular/bold bitmap data, synthetic italic, scaled glyph paths,
clipping. Tests check independent golden BDF rows at native size and produce
a PPM. The test is not a full Pango compatibility test or a layout engine
integration. Missing glyphs draw a box. Font families currently map to a
single monospace face. Ink extents are conservative cell bounds. Unsupported
RTL and input limits abort explicitly in this probe. Mixed-range attributes
(including embedded inline shapes), line breaking beyond basic LTR,
justification, ellipsizing, tabs customization, decorations, font features
and remaining API entry points are W04b work before native layout linkage.
No original engine code has been changed. Resource/performance testing
remains outstanding. Carry OFL.TXT and FONT-NOTICE.md with binaries.


## W04b / W05 (candidate)

Adds range size/weight/style/spacing/rise/inline shape attributes, per-line metrics, line spacing, basic tabs, alignment/indent, byte-based hit tests, elementary foreground/background and decoration painting. Existing W04a tests remain unchanged; W04b has independent range/shape/spacing fixtures. Fixed-cell LTR only: fallback font ignores family, stretch, shaping features and language; no full bidi, hyphenation, variable fonts, justification or ellipsizing (unsupported operations explicitly rejected where exercised). Attributes and text have bounded diagnostic limits; not yet an untrusted-web-ready implementation. W05 compiles upstream layout.c, paint.c (real text helpers), texture.c, anim.c and selection.c; linker GC may discard unused drawing code. The native layout probe calls ns_layout_build and checks original box geometry for blocks, padding, flex gap and text, using the actual cascade and replacement backend. Offline service boundaries reject media/image/SVG/MathML access. No fake geometry or replacement layout algorithm. W05 does not yet call ns_paint, prove paint closure, or measure target RAM/performance. All original upstream engine sources remain unchanged.
