# i486-musl experiment

Isolated from upstream main. First milestone: build genuine Weststar gfx and pinned Lexbor as static i486-musl executables with no SDL/font libraries/JS. This is NOT the full document engine; no CSS cascade, browser layout or text rendering in these probes. PNG serialization is omitted from a disposable copy of gfx-surface.c, not upstream source.

Next milestone: isolate the actual document layout/paint closure, replace ns_pango_* with bounded bitmap metrics and glyph painting, replace SDL platform services, and compile out QuickJS (not a runtime preference). Do not claim a browser build until it renders actual HTML/CSS with these dependencies removed.

CI uses Stele's pinned Monolith builder, checks ELF32/no interpreter/no DT_NEEDED, link maps and unstripped symbols, sizes, and runs qemu-i386 -cpu 486. QEMU user-mode does not measure real target RAM or timing. Full guest and real hardware measurements remain outstanding. GPL-3.0-or-later; preserve upstream attribution.

## W02 / W03

Compile the original Weststar DOM, Lexbor adapter, nscore, CSS syntax, media, calculation, property syntax, cascade and supporting HTML/XML/date code, without patching those sources. W02 checks the real DOM including implied paragraph closure, entity decoding, id lookup, and scripting-disabled noscript parsing. W03 asserts actual computed values for child and adjacent sibling selectors, specificity, !important and media query changes. These local-only probes use a single-threaded POSIX shim for clocks/environment, reject calls into URL or JS-regex services, and advertise no image support. They do not establish font, layout, paint, network, memory, or performance compatibility. New build or link failures must be investigated, not hidden by generic stubs. The 2 MB ceiling is reported for these new diagnostic binaries, not yet used as a failure gate. W01 remains independently gated.
