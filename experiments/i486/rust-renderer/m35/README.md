# Reading zoom and hard-edge SVG on the 486

V25 uses a smaller virtual viewport and a paint-wide transform when zoomed.
That transform disables the proportional bitmap text blitter and the text
line culling that uses its translation-only clip. The reading build
keeps layout, paint, hit testing, and scroll positions in the same device
coordinates. Its text scale changes the initial font size and explicitly
specified pixel font sizes and pixel line heights at cascade time.
Inherited values are computed once. Font-relative sizes follow reflow.
Fixed-width boxes retain their CSS widths. Images are a reading-mode
exception. Intrinsic image sizes, fixed CSS image dimensions and HTML
width and height attributes scale with the text. The CSS cascade scales
the pixel part of image dimensions before resolving font-relative or
percentage units. Relative units then resolve normally.

Size breakpoints use reading coordinates. At 125%, a viewport or
container that is 800 device pixels wide compares as 640 CSS pixels
for its width query. Width, height, inline-size and block-size ranges
follow the zoom. Ratios, orientation and stock device capabilities
keep their regular meanings. Viewport units in layout declarations
continue to use the actual viewport. Media-conditioned stylesheets and
responsive image sources are reevaluated when the zoom changes,
including when the browser still has pending images.

Zoom remembers a text byte on a line near the top of the viewport and
restores that line at the same screen offset after reflow. When an image
is the anchor it saves the proportional position within that image.
Fixed and sticky boxes and independently scrolling panels are excluded
from anchor selection. If a matching line or image cannot be identified
unambiguously, the old pixel position is clamped to the new page bounds.
The Back cache still requires
matching zoom for an immediate screen preview. The saved resource set
works across zoom changes.

Proportional faces use the existing bitmap strikes. The fixed face has
one native strike and samples it into 1-bit masks for other sizes.
Underlines, overlines and strikes use clipped one-pixel spans for
consecutive glyphs that share position and color. Explicit transforms
and glyphs used as vector paths retain the general painter.

Axis-aligned surfaces with the default image filter use integer
nearest-neighbor row stepping. CSS transformations that rotate or skew
still use the existing sampler. The old image filter can be selected
with `M35_FILTERED_IMAGES=1`. Nearest-neighbor can alias small details in
reduced photos. The previous exact half-size filter is still part of
that comparison path.

SVG defaults to hard edges. Its scanline converter finds pixel-center
crossings, computes each edge slope once, and emits opaque spans from
integer winding transitions. SVG opacity, source alpha, gradients,
strokes and clipping still use the existing compositing layer.
`M35_SVG_AA=1` selects the antialiased SVG renderer for comparison.
`M35_SVG_PROFILE=1` records the SVG render time separately from file IO,
SVG parsing and page presentation. Hard edges can lose subpixel details
in very small icons and expose stair steps on curves and diagonals.

## Reproduce

Use the pinned Monolith builder and the same base output as V25.

```sh
bash experiments/i486/rust-renderer/m23/build.sh --m25
bash experiments/i486/rust-renderer/m27/build-tuned.sh --reading
```

The result is `out/m35/stele-bitmap`. The previous `--incremental` build
continues to produce the V25 path at `out/m28/stele-bitmap`.
Run `test-reading.py` with the binary and an evidence directory under
Xvfb at 800×480×24, using `qemu-i386 -cpu 486`.

`make-benchmark-disc.sh` takes the V25 ISO, its matching SquashFS, the
candidate binary, and a new output ISO path. It adds the candidate and
fixtures at `/reading35`. It verifies both executable payloads.
`benchmark-86box.py` uses the same Monolith and Xfbdev setup for each
browser, 800×600 RGB565, 486DX2-66, 64 MiB and S3 Trio64V2/DX. It uses
the CD's Wikipedia fixture for zoom and scroll, then opens the same
external SVG fixture from a cold process and dropped filesystem cache.
The tool records both guest serial markers and VGA frames, so the
browser's render timer can be distinguished from visible output.

## Integration notes

- Keep CSS reading scale and backend device scale independent. Only the
  former changes layout. A future X11 or Win32 display scale should not
  silently change the cascade.
- Keep the binary bitmap and axis-aligned span operations available to
  each software backend. Their clipping and alpha handling belong to the
  shared painter. Measure rectangle upload, pixel packing and presentation
  in the platform backend.
- Benchmark the general rasterizer separately after establishing how
  often complex SVG and author transforms still reach it. A flag which
  only thresholds the coverage buffer at the end still pays for area
  integration.

## Measured against V25

These historical timing samples describe V25 and the original reading
build at `8d6ed16`, before fixed-image scaling and line anchoring.
One trial per build on the same 86Box 7.0 Shuttle HOT-433A at 66 MHz, with
64 MiB, S3 Trio64V2/DX, the same disc and Xfbdev at 800×600 RGB565. Each
browser decoded the images before the timed Wikipedia zoom. SVG was
loaded from the same local CD path after launching a fresh process and
dropping filesystem cache. First visible timings use the captured VGA
frames, sampled about every 265 emulated milliseconds. The scroll
timings use guest serial presentation markers. They compare each zoomed
page in its natural layout, so the two viewports contain different
content at 125%.

| Workload | V25 | Reading build |
| --- | ---: | ---: |
| Wikipedia 100% → 125%, first changed page frame | 30.23 s | 19.35 s |
| Wikipedia 100% → 125%, completed presentation | 30.24 s | 19.55 s |
| Wikipedia Page Down at 125%, completed presentation | 17.64 s | 3.56 s |
| Wikipedia Page Up back at 125%, completed presentation | 8.42 s | 4.02 s |
| 640×288 SVG with 72 paths, first visible artwork | 15.48 s | 11.77 s |
| SVG page, completed presentation | 16.79 s | 12.98 s |
| Wikipedia peak RSS after scroll | 13,980 KiB | 13,976 KiB |

The Wikipedia zoom raster phase fell from 14.84 s to 4.20 s. The reading
build spent another 5.43 s in cascade and 6.09 s in layout. The user-facing
elapsed time includes frame transfer and event handling. That 11.52 s
in cascade and layout makes a useful next target independent of X11.

The SVG raster phase in the reading build took 5.39 s in the 86Box run.
A separate single-binary QEMU 486-instruction-mode A/B used the SVG
smoothing switch and the identical input. Median SVG raster time over
three host-paced samples was 1.51 s smoothed and 0.88 s hard-edged.
Those are diagnostic host timings and are not 66 MHz measurements.

The i486 pixel checks passed for explicit and inherited font sizes,
`rem` widths, fixed box geometry, viewport anchoring, bitmap colors and
decorations, image sizes and sampling, SVG winding and clipping, and
zoom reset. Startup, progressive image loading, scroll interruption
and reverse-scroll pixels, CSS request overlap, offline Back and Forward
under memory pressure, and live chrome, scrollbars and CGI forms passed.

The executable grew from 3,324,260 to 3,332,452 bytes. Both binaries
extracted from the comparison ISO matched their benchmark inputs
byte for byte.

- V25 baseline commit `0224f4c`, executable SHA-256
  `d4edc99c3e5214a19629103cf14501881ec9c40c23b8597cf190f5035cef6417`.
- Reading executable SHA-256
  `c82f06b0401ddaa01e3d17790acb045943784f4d18cc7e80ea46e06687cc5310`.

## Follow-up verification

The original reading build reproduced both problems under QEMU's i486
instruction model. A CSS image stayed 96 px wide at 125%, and zooming
partway through a paragraph kept the old 800 px scroll offset even
though the text reflowed. With the revised build the image is 120 px
wide, the same line stays near the top of the viewport at a 906 px
scroll offset, and resetting zoom returns to 800 px. The fixture also
checks HTML dimensions, an inline SVG, mixed `calc()` sizes, percentage
and font-relative widths, fixed maximum width, and a fixed page header.

The frozen Wikipedia page also kept its table of contents in view
through 100%, 125%, 150%, and back to 100%. The scrollbar offset
returned to the original 960 px. Scroll repaint, browser controls,
and offline Back and Forward under memory pressure passed.

The breakpoint fixture checks the 100%, 125%, 150% and reset transitions.
It exercises viewport width and height, container inline and block axes,
range syntax, font and viewport units, mixed lengths in `calc()`,
stylesheet links, conditional imports and style blocks, and picture
sources. The prior build failed the first 125% viewport-width check.
