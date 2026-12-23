# Inset box shadows on the 486

Zen Garden 214 adds `box-shadow: inset 0 0 100px rgba(255,255,255,0.3)`
at its 1132 CSS-pixel breakpoint. An 800×600 window at 50% also
matches that rule. The old painter approximated the shadow with a
100 CSS-pixel stroke clipped to the border box. Its hard inner edge
made the background photo look divided into two layers. The same
rule is used on the attribution strip near the footer.

The block painter now clips inset shadows to the padding box and
uses the inverse coverage of a rounded cutout shifted by the shadow
offset and adjusted for spread. For a blurred shadow it samples the
cutout into A8 tiles and applies the existing separable blur three
times. Large blurs use a coarser sampling grid with bilinear
interpolation. A tile includes the support of the filter on each edge
and uses a grid aligned in paint coordinates, so repainting part of
the box preserves the sampling positions. The axis-aligned A8 sampler
interpolates the alpha with integer weights and reuses the vertical
blend for every destination pixel that touches the same source column.

Each tile's core is at most 192×192 samples. The blur radius in sample
coordinates is at most eight, keeping the two A8 buffers below 117 KiB
with the filter margin included. Tiles are released after painting.

## Verification

- Compared the frozen local page at 800×600 and 50% and at 1440×900 and
  100% with Chromium. The wide edge now fades into the photograph.
  The 800×600 header at 100% matches the previous build pixel for pixel.
- The i486 shadow regression covers the soft falloff, rounded padding
  clip, hard offset and spread at 50%, 75%, and 100%, and pixel parity
  after scrolling. The Acid2 zoom, bitmap reading, Wikipedia scroll,
  and memory pressure regressions passed.
- The new ISO carries the executable at `/header39/weststar`. The
  extracted executable was checked against the standalone build.
- The 800×600 RGB565 86Box run used the same 486DX2-66 and 64 MiB as the
  previous build. Single trials of the 75% to 50% zoom took 12.38 s
  with the original stroke, 17.44 s with the general soft-shadow sampler,
  and 13.35 s with integer alpha sampling. The two soft-shadow builds
  produced identical header pixels in the guest. The final browser
  reported 17,572 KiB peak RSS.

```sh
bash experiments/i486/rust-renderer/m27/build-tuned.sh --reading
xvfb-run -a -s '-screen 0 800x600x24 -noreset' python3 \
  experiments/i486/rust-renderer/m39/test-inset.py out/m35/stele-bitmap /path/to/output
```
