# M21 — bounded native static SVG + visual reference

M20 downloaded all CSS on the reported sites, yet GitHub's home was almost
blank, the repository had placeholder boxes and duplicate tab labels, and
Google News was missing icons. Restore the already-existing Weststar SVG
renderer, adapted to M09's sparse style accessors. No additional SVG library,
vector font stack, browser script engine, or SMIL animation runtime.

- Inline paths, shapes, fills, strokes, currentColor, viewBox, clip paths,
  supported gradients and local references; external SVG images rasterized
  into the existing texture/image cache. Encoded SVG capped at 256 KiB,
  output raster capped at 1024x1024, existing per-image/total image limits,
  bounded nodes/depth/mask storage. Large inline viewports are skipped.
- Existing bitmap glyph path is unchanged. SVG may use the existing
  antialiased shape rasterizer, not outline-font text.
- `M21_NO_SVG=1` reproduces original placeholder/unsupported SVG route.
  Frozen M20 pixel parity in this mode, exact no-SVG page parity, actual
  colored icon pixels, clickable inline SVG, and over-limit asset handling.
- Live captures include computed main/header/h1/h2 box diagnostics.
- Independent CI Chromium at the same viewport and Stele UA, with script
  execution disabled via DevTools BEFORE navigation, provides a reference.
  It is not shipped or measured as the target browser.

The full GitHub homepage can still rely on JavaScript and features absent
from the stripped engine. SVG is a confirmed cause of missing icon content,
not a promise of complete GitHub fidelity. Renderer limits are policy
choices for this low-memory experiment; still not a minimum-spec 486 benchmark.
