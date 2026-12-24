> Historical comparison. Links to external run files omitted. See the [current baseline](../HANDOFF.md).

# Warm navigation on the 486DX2-66

86Box emulates a 66.67 MHz 486DX2 and Shuttle HOT-433A with 64 MiB and S3 Trio64V2/DX VGA. Monolith and both browsers boot or launch from the optical CD. The guest serves the frozen assets over loopback HTTP. Dillo 3.3.0 uses its full-window mode and Weststar displays its toolbar. Both use the same 800 × 480 Xvfb screen, mirrored to VGA.

Each browser opens a launcher with an identical, page-specific link. The XTEST helper waits for the blue link to paint, positions the pointer, marks the guest serial stream, then clicks. The timed navigation occurs within the running browser process. Each browser visits each destination once, in a fresh browser process that has already loaded its launcher. The display and HTTP server stay running between pages. This measures warm process navigation to a new destination.

A first readable frame has a complete legible line of target text, either a heading or a line of body copy. Remaining launcher pixels in a sampled frame are allowed. The last observed redraw is the last page change during the recording, ignoring pointer-only changes and the launcher closing the browser. It represents a settled viewport only if rendering finished. The clock is the emulator clock, with samples about 0.51 seconds apart. The last visible redraw describes each browser's own layout. Dillo's Flex/grid and Zen Garden renderings visibly differ from Weststar's.

## Initial run and tuning

The V7 run boots Dillo and Weststar M26 from the same ISO. The V8 run uses identical replay files, Dillo binary and machine settings. Its tuned Weststar uses the new X11 presentation path, a 64-row first band on eligible pages, `-O2` for CSS, layout and paint, and viewport loading for CSS backgrounds. The V9 run repeats the pair from one ISO and adds a cache for Weststar's standard built-in stylesheet.

| Replay | Dillo V7 first readable | Weststar M26 V7 first readable | Weststar tuned V8 first readable | Dillo V7 last redraw | Weststar M26 V7 last redraw | Weststar tuned V8 last redraw |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Simple | 2.575 s | 7.199 s | 2.580 s | 2.575 s | 13.362 s | 7.202 s |
| Wikipedia i486 | 16.441 s | 30.825 s | 24.147 s | 36.986 s | 39.043 s | 40.069 s |
| CSS Zen Garden 214 | 3.095 s | 51.879 s | 5.145 s | 7.204 s | 65.747 s | 68.835 s observed |
| Flex/grid | 2.065 s | 6.682 s | 2.577 s | 2.065 s | 12.332 s | 6.172 s |

Simple is within one sample. Weststar spent 3.13 seconds collecting Wikipedia HTML and stylesheets, 6.45 seconds cascading the styles, and 9.47 seconds laying out the page. On Zen Garden, deferring CSS backgrounds made the initial text visible earlier. After the large JPEG arrived, one full viewport raster took 21.28 seconds. Additional image arrivals each triggered their own redraw. V8 and V9 both decoded the Zen Garden header emblem before the time limit, and an image repaint was still in progress when each recording ended. The settled Simple, Wikipedia and Flex/grid viewports match M26 pixel for pixel in the live VGA frames.

## Matched V9 optical CD run

| Replay | Dillo first readable | Weststar first readable | Dillo last redraw | Weststar last redraw |
| --- | ---: | ---: | ---: | ---: |
| Simple | 2.572 s | 2.571 s | 3.086 s | 7.194 s |
| Wikipedia i486 | 17.464 s | 24.144 s | 33.900 s | 39.553 s |
| CSS Zen Garden 214 | 3.094 s | 4.636 s | 7.717 s | 68.839 s observed |
| Flex/grid | 2.066 s | 2.054 s | 2.066 s | 5.650 s |

Simple and Flex/grid tie for first readable text within the frame sampling interval. On Simple the warm cascade fell from about 0.66 seconds in V8 to 0.094 seconds in V9.

## V10 half-size image scaling

Both browsers ran Zen Garden from the V10 disc with the same 486 settings. Weststar reached the first readable frame in 5.140 seconds, and Dillo in 3.081 seconds. The large background photograph appeared at 54.448 seconds in Weststar, down from 68.839 seconds in V9. The corresponding raster pass dropped from 21.336 to 7.134 seconds. Weststar's page finished at 70.884 seconds once the emblem was painted. Its settled document viewport matches the original M26 VGA frame pixel for pixel. Dillo's viewport settled at 7.704 seconds.

The resampler passed all four frozen viewport checks and the synthetic opaque and transparent reduction checks. The V10 changes are on the experimental branch.

## V11 incremental presentation

Weststar uploads each painted band as it becomes available and sends only affected bands when a deferred image changes the viewport. A whole-viewport effect can still force a complete repaint. The build retains the full CSS cascade, layout, WebP decoder, and image compositing. The browser still completes initial HTML collection, stylesheet processing, and layout before the first painted band.

The X11 stalled-response fixture put regular and CSS background image updates in two bands, painting 256 rows of the 434-row viewport. The same fixture matched the eager reference pixel for pixel after all bands arrived. A transformed document used the complete viewport and also matched the reference. All four frozen CSS captures, the WebP fixture, and RGB565 presentation passed. The static executable grew by 8,192 bytes relative to V10.

| Replay | Dillo first readable | Weststar first readable | Dillo last redraw | Weststar last redraw |
| --- | ---: | ---: | ---: | ---: |
| Simple | 2.058 s | 2.064 s | 2.058 s | 5.659 s |
| Wikipedia i486 | 12.845 s | 23.630 s | 30.308 s | 34.416 s |
| CSS Zen Garden 214 | 3.596 s | 4.636 s | 7.192 s | 54.457 s |
| Flex/grid | 2.067 s | 2.055 s | 2.067 s | 4.623 s |

The reduction from V10's 70.884 seconds to V11's 54.457 seconds on Zen Garden
retains the same settled document pixels. The last recorded changes to Simple,
Wikipedia and Flex/grid also match the prior Weststar settled viewports.
V11 spent 2.98 seconds collecting Wikipedia HTML and stylesheets, 6.03 seconds
cascading CSS, and 9.61 seconds laying out the page. Peak Weststar
resident memory on Zen Garden fell from 20,576 KiB on V10 to 17,264 KiB
on V11. The shared X server peaked at 9,224 KiB in both runs.

## V12 fully painted launcher repeat

V12 contains the same Weststar executable and replay corpus as V11. The
click helper checks a vertical strip of the launcher in both browsers over
12 consecutive samples before timing starts. The displays are sampled
roughly every 0.265 emulated seconds. The wait keeps repainting the main
launcher image outside the navigation measurement.

| Replay | Dillo first readable | Weststar first readable | Dillo last redraw | Weststar last redraw |
| --- | ---: | ---: | ---: | ---: |
| Simple | 1.593 s | 2.125 s | 2.124 s | 5.041 s |
| Wikipedia i486 | 16.440 s | 23.339 s | 31.286 s | 33.943 s |
| CSS Zen Garden 214 | 2.652 s | 3.720 s | 7.159 s | 53.558 s |
| Flex/grid | 1.340 s | 1.870 s | 1.605 s | 3.990 s |

## V13 deferred raster decoding experiment

This separate disc probes JPEG and PNG dimensions during layout and decodes
visible pixels after initial painting. Valid, offscreen and corrupt-raster
fixtures passed, including a single fetch per resource on the valid fixture
and the corrupt image fallback case.

On Wikipedia, the experiment lowered layout from about 9.61 seconds to
8.41 seconds compared with V11. Weststar reached readable text in
22.273 seconds on V13 and 23.339 seconds on V12. The settled viewport
matched V12 pixel for pixel and arrived at 39.769 seconds, compared with
33.943 seconds on V12. Dillo reached a readable caption in 13.000 seconds
on the same V13 CD. The later settle time kept the metadata experiment out
of the recommended V12 build.

## WebP

The optical fixture contains lossy, alpha, animated, mislabelled, oversized and malformed WebP. The tuned browser renders the four valid files and displays fallback for the two rejected files. The i486 automated test also compares pixels against PNG controls and checks the first animation frame. The full animation is outside this build's WebP feature.

## 16 MiB

The 16 MiB run remains pending the requested warm-navigation win. Dillo led the four V12 first-readable measurements.
