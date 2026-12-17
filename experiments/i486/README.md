# i486-musl experiment

Isolated from upstream main. First milestone: build genuine Weststar gfx and pinned Lexbor as static i486-musl executables with no SDL/font libraries/JS. This is NOT the full document engine; no CSS cascade, browser layout or text rendering in these probes. PNG serialization is omitted from a disposable copy of gfx-surface.c, not upstream source.

Next milestone: isolate the actual document layout/paint closure, replace ns_pango_* with bounded bitmap metrics and glyph painting, replace SDL platform services, and compile out QuickJS (not a runtime preference). Do not claim a browser build until it renders actual HTML/CSS with these dependencies removed.

CI uses Stele's pinned Monolith builder, checks ELF32/no interpreter/no DT_NEEDED, link maps and unstripped symbols, sizes, and runs qemu-i386 -cpu 486. QEMU user-mode does not measure real target RAM or timing. Full guest and real hardware measurements remain outstanding. GPL-3.0-or-later; preserve upstream attribution.