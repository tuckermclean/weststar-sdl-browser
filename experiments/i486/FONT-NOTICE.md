# Font attribution

The 8×16 normal and bold glyph tables in bitmap-glyphs.h are byte-for-byte
re-encodings of Protolith's 191-glyph subsets, from commit
b95c26d6453ee53b01caf8d1acebc2d65a07a7c8 (https://github.com/tuckermclean/protolith).
Original Terminus Font 4.49.1 by Dimitar Toshkov Zhekov; SIL Open Font
License 1.1, included verbatim in OFL.TXT. The subset is a modified
version, not distributed under the Reserved Font Name. The experimental
backend is called Weststar bitmap, not Terminus. Upstream release and
generator provenance follows:

# Terminus Font — attribution

protolith's `font-terminus-*` features embed a **191-glyph subset**
(printable ASCII `0x20–0x7E` and Latin-1 `0xA0–0xFF`) of **Terminus Font**,
by **Dimitar Toshkov Zhekov**, at 12 (regular only), 16, 20, 24 and 32
pixels, regular and bold. It is licensed under the **SIL Open Font
License, Version 1.1**: [`OFL.TXT`](OFL.TXT), copied verbatim from the
upstream release.

- Upstream: <https://terminus-font.sourceforge.net/>
- Version: 4.49.1, release tarball SHA-256
  `d961c1b781627bf417f9b340693d64fc219e0113ad3a3af1a3424c7aa373ef79`
- Extracted by `tools/gen-terminus.py` into `src/font/terminus/*.bin`
  (the tool documents the format and how to regenerate).

The subset, re-encoded into a different format, is a *Modified Version* in
the OFL's terms. protolith does not present it to end users as a typeface
named "Terminus Font" (the Reserved Font Name); the name appears only in
this attribution and in API documentation describing where the glyphs come
from. Programs that ship these glyphs must carry `OFL.TXT` with them
(OFL condition 2), for example alongside their own license notices.

