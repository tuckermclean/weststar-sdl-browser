# M03c: paint in bounded scanline strips

M03b establishes an 11.25 MiB peak for the bounded Wikipedia/Intel 486
replay, and a cold 16 MiB guest OOM after layout/CSS release while creating
the full 800x480 ARGB32 surface. The existing surface is 1,536,000 bytes
(1,500 KiB). Try 128, 64 and 32 rows (400, 200 and 100 KiB respectively).

No layout, style, DOM, font, resource or network policy changes. Build the
accepted M03b worker as-is. For each new worker, retain full CSS viewport
width/height and scroll; offset the backing surface by -top before creating
the graphics context. Traverse paint for each band and stream RGB rows in
order. Destroy each band before creating the next. One full layout per
request, no full RGB output buffer, no fallback to full-height painting.
The fixed-height strips are clipped by their actual surfaces; effects that
sample neighboring bands or depend on clip extents may differ. Detect those
differences instead of silently correcting or suppressing them.

* Eight binaries: four plain, four identically instrumented counterparts.
* Plain peak RSS and monotonic elapsed time in swapless i486 Linux guests;
  separate stage marks include actual allocated primary band dimensions.
* Twelve cases under 128 MiB, four independent 16 MiB boots (Wikipedia
  first, then blank) and one separate 64-row diagnostic boot.
* All 212 existing document cases, 12 prior scrolled views, plus three new
  boundary cases at four scroll positions, for 236 byte/header/CSS request
  comparisons per candidate. Compare to the M03b full-height worker, not a
  modern browser. Record changed pixel count and bounding box, and timing.
* Exact matching is required to qualify a band size. Cold Wikipedia success
  is reported independently. The workflow fails if measurements are incomplete
  or no candidate qualifies on fidelity. Raw logs are retained on failure.
* Scanline dimensions describe only the primary target. Layout retention,
  decoding, glyph caches, effect scratch surfaces, kernel memory and traversal
  cost are not automatically bounded by this change. This is not yet
  progressive DOM/layout or a persistent scrolling browser.

No new libraries, graphics stack, or upstream CI enablement.
