# M19: actual browsing defects

Do not count M18's opt-in double-layout preview as an end-user speed win. First content still waits for HTML/CSS and layout. This milestone targets observed failures instead:
- DOM hit target plus ancestor anchor instead of only text-range links. Same-document IDs, percent-encoded IDs, named anchors, cross-document fragment links and back/forward navigation. Scripts are not executed.
- Stop the bitmap text backend's explicit direction abort. Report its logical-order fallback instead. This does not implement bidi shaping or provide new Arabic/Hebrew/CJK glyphs.
- Log real stylesheet rejection causes (MIME, status, fetch, encoding, memory budget, media, parser, sheet limit). The default 512 KiB CSS memory limit remains. An opt-in bounded 2 MiB override is used for comparison only.
- Exercise GitHub's actual homepage using the static browser and retain the exact stylesheet diagnostics and screenshot. The public network run is diagnostic, not a deterministic CI gate.
- Test independent X11 click, local fragment navigation, blocked overlay, actual old/new crash fixtures, and unchanged real-corpus pixels.
