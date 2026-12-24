# Bounded hover and focus repaint

For supported color-only hover rules, the engine compares selector matches
under the old and new pointer states. It includes the affected subjects,
their descendants, and generated boxes in the paint bounds. A focus move
between native input fields includes both owning inline runs when their
displayed text stays stable.

The bounds are taken before and after layout. The painter regenerates the
original full-width bands that intersect their union. Keeping the reference
band boundaries preserves clipping and sampling for adjacent content. The
RGB comparison then limits X11 uploads to the changed spans. The small
rectangle path for simple background hover still applies. Layout changes,
unsettled assets, and effects with unproven bounds use the ordinary repaint.
This change covers native input focus and caret rendering. Author CSS focus
selectors retain their existing behavior.

## Same-machine comparison

Both executables ran from the same CD in 86Box on a Shuttle HOT-433A with a
486DX2-66, 64 MiB, and an 800×600 RGB565 display. The canvas was 800×434.
The reference was M41 at commit `de7b2d9`. Both builds rendered the same
frozen Acid2 file in the standard smoothing mode. Times end at the browser's
presentation marker and include the pointer warp or key injection.

| Interaction | Samples per build | M41 mean | M42 mean | Rows repainted |
| --- | ---: | ---: | ---: | ---: |
| Acid2 nose enter and leave | 4 | 1,765 ms | 1,023 ms | 434 → 128 |
| Native input focus, Tab to next field, Escape | 6 | 1,223 ms | 323 ms | 434 → 128–256 |

All ten 86Box canvas pairs matched pixel for pixel. Each Acid2 nose update
still uploads 288 changed pixels. Its CSS cascade and layout still run on
each state change. The new i486 executable is 3,361,124 bytes, up from
3,357,028 bytes.

The local QEMU i486 tests matched all 13 before and after frames for Acid2,
inline link color hover, native input focus, and a hover that changes layout.
The layout case exercised the full repaint fallback. Zen Garden and gradient
pixel parity, interrupted and reverse scrolling, and history cache memory
pressure also passed.

## Build and run

In the pinned builder, prepare the `--m25` build first, then run
`bash experiments/i486/rust-renderer/m27/build-tuned.sh --reading`.
The resulting executable is `out/m35/stele-bitmap`. On the comparison CD,
run `/bounds42/weststar` for M42 or `/damage41/weststar` for M41.

The M25 Actions workflow also runs the reading build and uploads its
`weststar` executable as `weststar-i486-cd`, with `SOURCE_COMMIT` and
`SHA256SUMS`. For a CI-backed disc, verify that manifest, package the
downloaded executable, and compare the executable extracted from the
finished disc with the artifact.

```sh
xvfb-run -a -s '-screen 0 800x480x24 -noreset' python3 \
  experiments/i486/rust-renderer/m42/test-bounds.py \
  /path/to/m41 out/m35/stele-bitmap /path/to/acid2.html /path/to/results
```
