# Incremental X11 presentation for the 486 CD

The live X11 browser uploads each completed document band as it is painted.
The HTML, author CSS, and initial layout are still processed before the first
band. The full document stays available for scroll and link hit tests.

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

Run `m27/build-tuned.sh --incremental` in the pinned builder after
`m23/build.sh --m25`. The CD uses `out/m28/stele-bitmap` as
`/weststar/stele-weststar-tuned`. An optional `M28_CARGO_TARGET_DIR` points
to a writable build cache. `M28_LEGACY_PRESENT=1` restores the original
first-band and final-frame presentation for debugging.
`M28_FULL_IMAGE_REDRAW=1` repaints all bands on image arrival for comparison.

The stalled-resource fixture is `m25/test.py --damage`. Add `--backgrounds`
to exercise CSS background damage and pixel parity after scrolling. The
same optical-disc replay uses the existing `period/warm.sh` runner.
