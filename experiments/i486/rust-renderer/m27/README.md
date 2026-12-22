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
