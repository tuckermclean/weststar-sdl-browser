# M18 — progressive visible presentation

M17 times completed RGB viewport rasterization, not the first pixels sent to a display.
M18 preserves the existing 128-row band boundaries and damage policy. A synchronous
non-reentrant C callback runs after a complete band has been copied and its ARGB
surface freed. On a new document, Stele publishes the first nonuniform band (including
preceding uniform bands) immediately, then publishes the finished viewport. Uniform background fills do not count as document-content
presentation (including the legacy compositor’s RGB 254 near-white). Both X11
and framebuffer paths share the same compositor and presentation path. Existing
capture/hit/scroll paths preserve the M17 behavior.

Optional `M18_DEFER_IMAGES=1` experiment: lay out with image requests suppressed,
present a complete provisional viewport, free that document, reopen from the same
HTML and replay the bounded CSS responses, then render the full document normally.
The preview can shift when intrinsic image sizes become known. It duplicates layout
work, and the CSS-response cache can occupy up to the existing 512 KiB CSS budget
plus metadata. It is deliberately not the default. If no image was requested the
original document is retained. No new event handling is enabled during loading.

The tests compare finished screen pixels against the frozen M17 static executable,
check identical resource GET counts (including nested CSS imports), verify 88
scroll frames byte-for-byte, and use an independently read Xvfb window while an
HTTP image response is explicitly blocked. Screenshot artifacts include actual
provisional and final X11 frames. The diagnostic raw-surface sink timings include
compositing and writing the frame; X11 timings include the present call. Neither
timing is a period-clock 486 benchmark or a hardware scanout measurement. Only
the optional mode gets ahead of image loading; neither mode streams HTML or CSS
or permits user interaction during synchronous load.
