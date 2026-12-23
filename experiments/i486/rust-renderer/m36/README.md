# CSS layout and paint conformance on the 486

The reading build applies this patch after the zoom and incremental
rendering patches. The input Acid2 document is the existing Stele
fixture at `b6c7f8bbe3553d831e42b978259e194244d9fa2a`. This build uses
its original bytes. The comparison CD adds a local reference page and
the published reference image so both links work offline.
[WaSP Acid2 guide](https://www.webstandards.org/action/acid2/guide/index.html)
[Acid2 reference image](https://commons.wikimedia.org/wiki/File:Acid2_reference.png)

## Engine changes

- Fragment navigation converts a box's stored margin-edge position to
  its border edge. The Acid2 link now lands at 2,597px. The heading's
  2,400px top margin was the missing offset.
- Block flow carries the largest positive and most negative adjoining
  margins separately through empty boxes. Floats account for the
  preceding block margin. A negative child margin can pull following
  flow upward while a block's used content height bottoms out at zero.
- A CSS table with direct cells creates an anonymous row and cells for
  the intervening siblings. Empty nested tables honor specified
  dimensions.
- Unsupported embedded objects show their DOM fallback. Image data
  URLs that decode successfully use a replaced image box with their
  own background, padding and border. Image URL keys can reach 16 KiB
  for inline data and the original aggregate key budget still applies.
- CSS declaration parsing recognizes comments between shorthand
  components. Square solid borders with different colors join at their
  inner corners. Inline content paints above sibling floats in a
  shared clip and coordinate space.

For integration, move the changes into the original style parser,
layout and painter sources. Move the fragment correction into the
browser's navigation engine and carry the image key limits into the
resource cache. Keep the test fixtures separate from engine code. The
general remote-object and embedded-document paths still use fallback
content in this reading build. The static Acid2 face has the full
shape and both eyes at 100 percent. The nose hover color and CSS
suppression of the shell scroll bar are still outstanding.

## Visual regression checks

The X11 test clicks the Acid2 link and checks that the document is
fetched once. It also follows the reference link if the offline
reference page is present. The 168×168 face has 40 pixel differences
against the published image. Sixteen eye pixels differ by one channel
step and 24 pixels differ by the choice of side at a diagonal border
tie. The check allows those rounding differences and checks the
heading and surrounding face geometry. The same face was captured on
the DX2-66 in RGB565.

The Zen Garden replay used the archived Zen page template and the
original design styles and assets at
`bc4c959ac50af769ca188a5f55a8466eb1a333f5`. It captured designs 001,
005, 100, 150, 200 and 214–221 at CSS scroll positions 0 and 480.
Twenty-four of 26 viewport images match the previous Weststar build
exactly. In 218, the mixed-color border joins restore the header
triangle in the same position as Chromium. In 215, the preamble's
relative float now leaves the same 10px gap after the summary as
Chromium. Absolute vertical positions differ because the rest of the
layout and font metrics differ.
[Zen Garden source revision](https://github.com/mezzoblue/csszengarden.com/tree/bc4c959ac50af769ca188a5f55a8466eb1a333f5)

The 486-mode X11 reading suite also passed bitmap text, fixed image
zoom, scroll anchoring, size breakpoints and SVG clipping. The
offline-history suite passed Back and Forward with network access
cut, including external CSS and images. The RGB565 scroll test
passed frame stability, repaint interruption, cached reverse scroll
and pixel parity with full redraws.

## 86Box measurements

Both builds ran on the Shuttle HOT-433A 486DX2-66 with 64 MiB,
S3 Trio64V2/DX, and 800×600 at 16 bits per pixel. The comparison uses
the immediately preceding reading build, `3a65fe0`. Zoom and scroll
times run from the key event to presentation. SVG includes guest
launch and presentation. These are one run per build.

| Check | Previous | CSS fixes |
| --- | ---: | ---: |
| Wikipedia viewport raster at 100% | 4.502 s | 4.504 s |
| Wikipedia zoom to 125% | 19.622 s | 19.625 s |
| Wikipedia scroll down at 125% | 3.619 s | 3.634 s |
| Wikipedia scroll back at 125% | 4.006 s | 4.017 s |
| SVG launch to completed presentation | 13.136 s | 13.271 s |
| Wikipedia peak resident memory | 13,972 KiB | 14,032 KiB |

Acid2 reached first presentation in 2.69 s from browser startup.
The guest launch-to-settled times were 7.28 s for Acid2, 31.88 s for
Zen Garden 214 and 19.92 s for Zen Garden 218. Those three runs used
the candidate.

A separate run began with a zero-row repaint on the warm reverse
scroll. The tmpfs ballast brought the browser's observed
`MemAvailable` down to 6,292 KiB. It dropped its render-cache budget
to zero and evicted 1,613,052 bytes. A reverse scroll under pressure
rasterized 320 rows. After ballast removal, another reverse scroll
again rasterized zero rows.

Build with `m27/build-tuned.sh --reading`. The comparison CD includes
`/conformance/baseline`, `/conformance/candidate`,
`/conformance/acid2.html`, and three original Zen Garden replays.
The candidate used in 86Box matches the standalone build byte for byte.
