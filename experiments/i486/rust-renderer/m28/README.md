# Incremental X11 presentation for the 486 CD

The live X11 browser uploads each completed document band as it is painted.
The HTML, author CSS, and initial layout are still processed before the first
band. On an empty window, it shows the opening and layout stages until the
first visible content is ready. The full document stays available for scroll
and link hit tests.

The live X11 browser paints styled content before fetching external images,
including pages opened from the CD. Fixed-size images and CSS backgrounds
load on demand. Images needed for intrinsic dimensions also start after the
first paint, with visible images first. If a decoded size changes layout,
the browser updates the existing document with the actual dimensions.
Set `M25_EAGER_IMAGES=1` to compare eager loading or
`M30_EAGER_INTRINSIC=1` to fetch layout-dependent images before painting.

When a delayed image becomes visible, the renderer remembers the paint bands
where it found that placeholder. A decoded image invalidates those bands in
the existing viewport. The painter expands damage across intersecting local
effect bounds and repaints the full viewport if the effect extent is unsafe.
It uses the same CSS painter, image decoder and compositing path as before.
The X11 image worker starts the next visible request before painting the
previous response.

The X11 client packs document RGB directly into the destination pixel
format. Browser controls fit in a separate strip buffer. This avoids
allocating and uploading a second full-window frame for each image update.

For scrolls where the renderer can reuse pixels, the X server shifts the
overlap before the renderer paints the uncovered rows and CSS damage. Other
scrolls paint fresh bands. Fixed-position content and pending image visibility
still follow the painter's existing full-redraw rules. `test-scroll.py`
checks the X11 pixels against a full repaint at the same positions. A cache retains up to 64 valid rows just past each
edge of the viewport. Reversing an ordinary scroll can show those rows
before painting anything else. Pixel storage is capped at 300 KiB at
800 pixels wide and allocated only when a view first scrolls. An image
arrival invalidates the recorded bands where the placeholder appeared.
Untracked image effects and changes to layout invalidate the cache. CSS
effect rows can be shown immediately from their original scroll position
while the normal reference-band repaint completes.

The X11 window is mapped with an opening message already in its backing
pixmap. With a window manager, the browser takes its first layout size from
the settled mapped window. Without a window manager, it uses the requested
size immediately.

An X11 input thread polls the connection while the browser thread paints.
The input thread can shift already presented rows during a repaint. The
browser thread drops obsolete paint output, abandons the old paint at a box
or band boundary, and repaints the latest viewport. Queued input also
preempts navigation, resize and image-damage paints. All document and
renderer state stays on the browser thread. No extra viewport buffer is
needed for the input thread. The RGB buffer keeps the rows that finished
painting when interrupted. A row mask follows those pixels through subsequent
scrolls. The browser redraws overlapping rows only when marked dirty by image
changes or CSS effects, and reuploads cached rows lost during a preview shift.

Run `m27/build-tuned.sh --incremental` in the pinned builder after
`m23/build.sh --m25`. The CD uses `out/m28/stele-bitmap` as
`/weststar/stele-weststar-tuned`. An optional `M28_CARGO_TARGET_DIR` points
to a writable build cache. `M28_LEGACY_PRESENT=1` restores the original
first-band and final-frame presentation for debugging.
`M28_FULL_IMAGE_REDRAW=1` repaints all bands on image arrival for comparison.

The stalled-resource fixture is `m25/test.py --damage`. Add `--backgrounds`
to exercise CSS background damage and pixel parity after scrolling. The
same optical-disc replay uses the existing `period/warm.sh` runner.

`test-startup.py` holds the main document response to check for visible
startup feedback. It then opens a fixture through a file URL and checks
that the visible images paint while the offscreen image stays deferred.

## Browser controls

The X11 thread renders chrome and handles address edits independently of
document requests, layout and paint. Back, Forward, Reload and address
submission are disabled from the moment a navigation is accepted until its
document is ready or the request fails. The address bar stays editable.
Use Ctrl+L to select the address, Alt+Left and Alt+Right for history, and F5
to reload. The status bar shows the document, stylesheet, layout or image
stage and displays the current zoom.

Page scrollbars appear on axes with document overflow. Both thumbs can be
dragged. The mouse wheel and scrollbar tracks work inside CSS overflow boxes.
Shift+wheel scrolls horizontally. The viewport fits
inside an allocation budget of 3840 × 2160 pixels and supports windows up
to 4096 pixels tall. The scroll row cache stays within 300 KiB at all widths.

Ctrl+Plus, Ctrl+Minus and Ctrl+wheel change page zoom from 50% to 200%.
Ctrl+0 resets it. Zoom changes CSS layout and scales both the paint and the
hit-test coordinates. The page retains entered form values during resize
and zoom.

Click a text or password field, or use Tab and Shift+Tab to move between
fields. Click a submit button or press Enter to submit a plain form with
GET or URL-encoded POST. Password fields use the renderer's masked input.
The browser retains cookies in memory for the session. Use
`--trusted-network` for HTTP and HTTPS pages, as with ordinary navigation.
`test-browser-controls.py` runs a local CGI fixture under the same i486
CPU target and checks chrome, resizing, scrollbars, page zoom and login.
