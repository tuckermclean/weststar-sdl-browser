# M27 WebP and warm navigation

The experimental i486 browser decodes WebP using the pinned pure Rust
`image-webp` decoder. The existing encoded-image and decoded-pixel caps
also apply to WebP. Animated files display their first frame. Both eager
loading and the viewport worker use the same decoder and alpha handling.

X11 updates the loading chrome with small rectangle uploads. It keeps the
previous document visible during navigation and clears any remaining old
rows on the server when the new document's first band arrives. RGBA data
takes a direct packing path for little-endian XRGB8888 and RGB565 visuals.

The scripts in `period/` drive the CD benchmark. The guest runs Xvfb and
mirrors the 800 × 480 screen to VGA. Each browser opens a local launch page
and paints its link before timing starts. The same XTEST click opens the
same HTTP replay in either browser's existing process. The serial
`WARM_BEGIN` and `WARM_END` messages bracket the guest's frame recording.
The four replay documents and their encoded assets stay unchanged.
The updated click helper checks a vertical strip of the launch link over
12 consecutive samples to let the launcher finish painting before timing.

## Tuned CD build

Run `bash experiments/i486/rust-renderer/m27/build-tuned.sh` in the pinned
builder after `m23/build.sh --m25`. Install `out/m27-tuned/stele-bitmap` on
the CD as `/weststar/stele-weststar-tuned` and install `period/warm.sh` as
`/weststar/warm`. The timed launcher selects the tuned binary with
`/weststar/warm weststar-tuned` and Dillo with `/weststar/warm dillo`.

The tuned build compiles the browser ABI, CSS, layout, and painter with
`-O2`. It reduces the first paint band to 64 rows on documents without
compositing risks. Paint-only CSS backgrounds use the viewport image
queue when `M27_DEFER_BACKGROUNDS=1`. Masks, border images and list markers
retain their original behavior. `M27_CACHE_UA=1` keeps the built-in
standards-mode stylesheet across navigations while releasing page CSS.
The CD launcher enables these settings. `M15_PROFILE=1` includes separate
timings for HTML and stylesheet collection, cascade, layout and raster.

Pass `--resample` to build the additional `out/m27-resample/stele-bitmap`
candidate. The fast path uses the original four texel weights for exactly
2:1, axis-aligned ARGB32 reduction on whole or half pixel boundaries.
Other image transforms use the existing sampler.
