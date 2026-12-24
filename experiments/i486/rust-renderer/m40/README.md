# Horizontal gradient row reuse

Zen Garden 214 uses a horizontal gradient for the main body at its
wide breakpoint. The prior renderer reused the gradient's color
table and sampled the same colors on every scanline. On the 486,
temporarily omitting only that gradient cut about 3.6 seconds from
the 75% to 50% zoom. The optimization targets that sampling work
with the original CSS and images.

For a rectangular draw, an exactly horizontal linear gradient whose
transformed x coordinate is independent of destination y uses the
normal source sampler for the first row. The painter reuses that
premultiplied ARGB row from its existing draw buffer. All rows still
use their own clip and mask coverage. A fully covered ARGB row can
be copied directly when source compositing replaces the destination
or when the sampled row is opaque under over compositing.

Confining reuse to a single draw keeps the row tied to its original
clip bounds, pattern state, and transform. There is no persistent
gradient cache. The sampler's existing hard-stop rounding carries
through to the fast path.

## Verification

- Pixel parity with commit `36ea6bc` on all 13 X11 viewport captures.
  The tests include Zen Garden 214 at 800×600 and 50% zoom and
  1440×900 at 100%, plus hard stops, repeating and translucent
  gradients, rotated and rounded regions, zoom changes, and scrolling.
- Acid2 zoom from 50% to 200%, bitmap reading, inset shadows,
  Wikipedia scroll frame parity, and the history cache under memory
  pressure passed under QEMU's i486 CPU model.
- The new ISO carries the candidate at `/gradient40/weststar`. On
  extraction, both benchmark executables and Zen Garden's HTML and
  CSS matched their original files byte for byte.

## 86Box comparison

Both executables ran from that ISO on the same 486DX2-66 with 64 MiB
and an 800×600 RGB565 display. The X11 document canvas was 800×434.
Each executable settled the original Zen Garden page, then ran two
75% to 50% zooms.

| Build | Trial 1 | Trial 2 | Mean |
| --- | ---: | ---: | ---: |
| Previous release | 13.356 s | 13.219 s | 13.288 s |
| Gradient row reuse | 11.447 s | 11.344 s | 11.396 s |

Mean raster time fell from 9.346 s to 7.452 s. The complete guest
screenshots at 50% matched byte for byte over decoded pixels in
both trials.

## Reproduce the pixel comparison

```sh
bash experiments/i486/rust-renderer/m27/build-tuned.sh --reading
xvfb-run -a -s '-screen 0 1600x1000x24 -noreset' python3 \
  experiments/i486/rust-renderer/m40/test-gradients.py \
  /path/to/previous out/m35/stele-bitmap /path/to/zen-214.html /path/to/output
```
