# M17 — clip-aware direct bitmap text

M16 identified text rasterization as 98.3% of one Wikipedia one-row paint,
and showed why tightening the general 400px box-culling margin is unsafe.
M17 retains that margin, the damage plan, accepted X.Org PCF bitmap strikes,
and exact layout/hit-test metrics. No change to the Stele Rust shell.

## Path

- Extend the actual W07e gfx context with a zero-allocation, native 1-bit
  proportional strike blitter. MSB-first row runs are drawn only where they
  intersect the current device-pixel clip, including the real band offset.
  Native integer enlargement is supported. Reuse the same solid OVER
  compositor and clip mask; no intermediate glyph surface or polygon.
- Cache two conservative vertical ink bounds per line (8 bytes per cached
  line). Include actual bitmap bearings, rise, mono metrics, integer rounding,
  decoration reach and full line backgrounds. Skip only wholly outside lines
  under an integer translation and bounded OVER. The path-only API,
  transformed/fractional CTMs, unsupported operators/sources, non-ARGB32,
  and proportional characters with text decorations retain original rendering.
  The prior mono fast path is unchanged.
- `M17_SLOW_TEXT=1` disables both new optimizations for comparison in the
  candidate executable. `M17_STATS=1` yields blit, clipped, legacy and line-skip
  counters; with M16_PROFILE, exact per-band text timings are also available.
  Timing A/B runs leave diagnostics off. No global culling-margin override.

## Acceptance

- 720 deterministic direct-glyph tests: random masks, scale, partially visible
  bits, tiny bands, rectangle and antialiased mask clips, opacity, negative
  bearings/origins, and unsupported transform/operator/pattern fallback.
- 126 mixed-font layout comparisons with actual X.Org strikes in CI: rise,
  background, decoration, foreground alpha, path-only, baseline-only,
  wrapping, fractional transforms, larger sizes and variable band offsets.
- Exact full RGB, height and dirty-row parity against frozen M16 for real
  Wikipedia and Zen Garden, baseline and adversarial HTML, distant shadows
  (keep the 400px margin), and dense mixed text. Force old path and profile
  mode on representative real/document stress pages to prove both parity
  and that direct drawing and line culls actually occur.
- Report first raster, engine open plus first raster (excludes initial HTML
  transfer), median scroll, small-damage scroll, binary bytes. Compare
  unprofiled variants; QEMU user-mode timings are not period 486 clock rates.
- Local x86-64 probes pass at -O2 and -Os LTO using a synthetic atlas and
  the actual generated source chain. Actual fonts and i486 static ELF need CI.
