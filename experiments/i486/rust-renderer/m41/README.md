# Hard-edge paint and rectangular X11 updates

The `AA` button beside the address field toggles hard edges in the
i486 X11 browser. The initial mode uses the previous painter settings.
Hard-edge mode uses the integer-crossing scanline path for CSS curves
and polygons where it can. Regular bitmap text, images, layout, and
the existing SVG policy still use their normal paths. Changing modes
repaints at the current scroll position and drops rendered previews
created in the preceding mode.

On same-position hover and image repaints, the last committed RGB
viewport is the comparison buffer. Packing writes only different
RGB pixels. It records up to two horizontal ranges per row to keep
distant changes separate. X11 groups matching ranges into compact
rectangles and uploads those to the backing pixmap and window. The
scrollbar overlay stays outside the upload area. A cancelled paint
invalidates the RAM-to-backing correspondence and triggers a regular
repaint.

A plain block leaf affected by a local `background-color` hover rule
can also limit rasterization to its old and new bounds. The CSS engine
parses those declarations before the check. This path requires simple
local selectors and a document without paint effects, textures,
scrolled blocks, or container-dependent geometry. More complex cases
use the reference painter and still compare pixels before X11 upload
when the viewport geometry matches.

The new CD includes the candidate at `/damage41/weststar` and the
previous candidate at `/gradient40/weststar`. The executable and the
frozen Zen Garden HTML and CSS were checked after ISO extraction.
The static i486 executable grew from 3,348,836 to 3,357,028 bytes.

## Verification

- The i486 X11 test changes a 32×24 swatch with 768 uploaded pixels,
  moves between two distant swatches with 1,536 pixels in two
  rectangles, and checks a sibling selector with 1,200 changed pixels.
- The toolbar test switches a rounded CSS shape from smooth to hard
  edges and verifies pixel parity when switching back.
- Acid2 hover and zoom, Zen Garden and gradient pixel parity, stable
  Wikipedia scrolling, browser controls, and history cache pressure
  were exercised against the experimental branch.

## 86Box hover results

Both builds ran from the same CD on a 486DX2-66 with 64 MiB and an
800×600 RGB565 display. Each time includes the guest pointer warp
and ends at the browser's completed presentation marker. The document
canvas was 800×434. All five before/after document captures matched
pixel for pixel in smooth-edge mode.

| Hover action | Previous mean | Rectangular update mean | Uploaded pixels per update |
| --- | ---: | ---: | ---: |
| Enter, move between, and leave 32×24 swatches | 1.76 s | 0.53 s | 768, 1,536, 768 |
| Enter and leave the Acid2 nose | 2.63 s | 1.77 s | 288 each |

The previous build uploaded the full 347,200-pixel canvas for
each action. The Acid2 nose still takes the reference raster path.
The single swatch raster covers 34×26 pixels, including its edge
margin. In the measured swatch runs the cascade took about 0.41 s
per action.

## Reproduce the local tests

```sh
bash experiments/i486/rust-renderer/m27/build-tuned.sh --reading
xvfb-run -a -s '-screen 0 800x480x24 -noreset' python3 \
  experiments/i486/rust-renderer/m41/test-damage.py \
  out/m35/stele-bitmap /path/to/output
```
