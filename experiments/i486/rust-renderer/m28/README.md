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

Scrolling, resizing and image damage leave the last complete view visible
while the renderer works. An X11 transaction stages the changed rows and
scrollbar positions in the backing pixmap, then copies the completed result
to the window. Small vertical moves can copy the overlapping area on the
server and upload only the exposed strip and repainted rows. Opening a new
page normally still presents bands progressively.

The renderer retains clean, document-anchored rows in 32-row bands. It can
reuse bands beyond the immediately preceding viewport, including across page
jumps. Pending-image rows and viewport-dependent effects go through the normal
painter. Image arrivals invalidate intersecting bands. Canvas relayout and
horizontal panning clear the cache so pixels from different layouts or
horizontal origins cannot mix.

The offscreen bands and one Back snapshot share a budget. The snapshot uses
the X server's native pixel format and reappears while the page is restored.
Viewport size and zoom must match for instant display. Back can still restore
the saved scroll position even after discarding the snapshot. The browser samples available guest memory during
idle time and before navigation. The budget is at most one twenty-fourth of
guest RAM, capped at 8 MiB. Low headroom discards offscreen pixels. Nearby and
recent bands have priority during partial eviction. `M33_CACHE_KIB` can lower
the cap. `test-render-memory.py` supplies controlled memory readings to exercise
eviction and recovery during a live X11 session.

The X11 window is mapped with an opening message already in its backing
pixmap. With a window manager, the browser takes its first layout size from
the settled mapped window. Without a window manager, it uses the requested
size immediately.

An X11 input thread polls the connection while the browser thread paints.
The browser drops obsolete work at a box or band boundary and keeps valid
RGB rows in the existing CPU viewport. An interrupted paint never publishes
an incomplete scroll frame. Only the final transfer holds the X11 connection
for the presentation transaction. X11 input and address editing stay
independent of the document engine.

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
to 4096 pixels tall.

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

## History replay and cold stylesheet requests

Back and Forward can rebuild the adjacent history entry from its saved HTML,
stylesheet responses, and encoded images. The retained page releases its layout
tree and decoded textures. Saved responses are kept in memory and have their
own limit, capped at 8 MiB across the current and previous page. When headroom
falls, Weststar keeps a smaller allowance, with HTML and CSS ahead of images.
Unavailable or evicted responses use the existing fetch path. Responses marked
`Cache-Control: no-store` are left out of history replay. Reload fetches a new
document and resources.

On a host or guest with at least 16 MiB available, Weststar can overlap a linked
stylesheet request with one lookahead request. It still consumes sheets and
imports in cascade order. Both HTTP stylesheet transfers have a bounded wire
size. The cold-load fixture compares this path with `M34_CSS_SERIAL=1` and
checks that the requests overlap and the cascade still renders the same pixels.
