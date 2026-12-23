# CSS box geometry at reading zoom

At 50% in an 800×600 window, Zen Garden 214 selects its 1600 CSS-pixel
layout. The stylesheet places the resources list at `top: 1330px`
in that range. The previous reading build shrank the type and retained
the 1330-device-pixel offset, putting the bottom of the list in the page
footer. The new layout places the list at device y=665 and gives it
195 pixels of height. The footer starts at y=1425.5.

The same scale mismatch affected Acid2's rows, borders, clipping
rectangles, and background tiles. Apply authored absolute lengths at
cascade time, before inheritance and font-relative resolution. Scale
the absolute component of mixed expressions and preserve their relative
bases. Keep viewport and container size queries in logical coordinates.
Intrinsic backgrounds use the same reading scale as intrinsic images.

The bitmap text adapter returns the laid-out rectangle of an inline
shape using the line baseline and the shape's vertical offset. Its old
line-wide result discarded that offset. This placed Acid2's tall-line
image partly inside a five-pixel overflow clip at 50%.

When zooming or resizing at an active fragment, find the target's
updated position after reflow. After the reader scrolls away from the
fragment, use the existing reading-position anchor when zooming.
Fractional edges can still blend over a pixel. The test checks the
face's solid regions and looks for exposed red and red below the face.

## Verification

- Acid2 reference comparison and nose hover at 100%, and the real X11
  zoom sequence from 50% to 200%, under QEMU's i486 CPU model.
- Zen Garden 214 at 800×600 and 50%, plus 1200×760, 1440×900, 1920×1080,
  and 2400×1000 at 100%. Control captures used the same local fixture in
  Chromium. Its wide sidebar also extends across the start of the
  participation band at 1920 and 2400 pixels. The author positions the
  sidebar separately and the two browsers use different font metrics.
- Bitmap text, CSS and HTML image scaling, viewport and container
  breakpoints, and SVG clips in the reading regression.
- X11 navigation controls, scrollbar and form input, scroll frame
  continuity, reverse-scroll cache, repaint interruption, and offline
  Back and Forward with pressure eviction.
- The refreshed bootable CD carries the candidate as
  `/geometry38/weststar`. The executable extracted from the disc and
  the standalone binary match byte for byte.
- The disc booted on the same 86Box 486DX2-66 with 64 MiB and Xfbdev at
  800×600 RGB565. The Acid2 screenshots passed the face check at 50%,
  75%, 100%, and 125%. Zen Garden 214 at 50% scrolled to the footer
  with the resources clear of it. The process reported 17,072 KiB RSS
  and 17,588 KiB peak RSS after that scroll.

The reading build remains the entry point for this experiment.

```sh
bash experiments/i486/rust-renderer/m27/build-tuned.sh --reading
xvfb-run -a -s '-screen 0 800x600x24 -noreset' python3 \
  experiments/i486/rust-renderer/m38/test-zoom.py \
  out/m35/stele-bitmap /path/to/acid2.html /path/to/reference.png /path/to/output
```
