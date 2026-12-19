# T01: document-web typography, before a Rust rewrite

Keep the successful asset-inclusive R00b worker untouched as control.
Build the same Weststar W07e2 compact ABI and R00b raster-cache worker with
only its text adapter replaced. No new target font library.

Host Pillow/FreeType generates 1-bit Liberation Sans / Serif regular and bold
strikes at 12 and 16 CSS px. Scaled glyphs use bearings and advances from the
strike; the nearest selected strike is scaled to the requested size. Italic
is synthetic. Latin-1, selected Latin Extended-A letters (including Bosnian),
common punctuation and replacement glyphs are included; other scripts are
not claimed. Existing W07e monospace and its native-size fast path remain.
Actual font names are aliases for three generic families, not webfont matching.
The generator records the exact source font digests, host FreeType version,
font license and raw payload size; it emits no actual TTFs into the target.

Improvements: proportional advances, font-derived ascent/descent and ink bounds,
family attributes, first approximation to inter-word justification (not last
paragraph line, no tabs), safe sizes including zero/subpixel, and graceful
fallback for currently unsupported ellipsizing and line clamps. Limits: LTR,
no complex shaping, no kerning, no actual webfont rendering, 128 CSS px size
cap, no new attempt to implement full CSS typography. Text paint uses upstream
gfx paths; no host-composited text pages.

The CI gallery compares Firefox, pinned Stele, R00b and T01 on identical
asset-inclusive local snapshots, plus a text specimen and justification fixture.
There is an independent i486 probe for proportional glyph metrics, aliases,
ink, justified width/positions, size limits and actual glyph painting.
Host unit checks are useful but do not prove an i486 build.

Static ELF/link audits still forbid desktop font libraries in the target. Record
worker file sizes and raster atlas payload. Report host QEMU elapsed time and
pixel MAE only as diagnostics. No whole-guest RAM or floppy-fit claim; optimize
size after visual/behavioral improvement is demonstrated. Native image cache
still uses host-decoded rasters as in R00b. Site-specific rendering failures
must stay visible; do not alter a reference screenshot to improve the score.

## T01a: reliable Zen Garden acquisition

The first T01 run passed the i486 build, dependency audit, native and
typography probes, but every live Zen Garden page timed out. Use the project's
official repository at commit bc4c959ac50af769ca188a5f55a8466eb1a333f5 for
these ten designs instead: the site's own PHP template and selected design,
with its original checked-in CSS and image/font assets. The snapshot adapter
maps only Zen Garden origins to the pinned source tree; other eligible hosts
keep the original R00b acquisition rules. Manifest metadata identifies this
as an upstream-source reconstruction, not a current live-site snapshot.
External font services may still be unavailable; their failures are recorded.
The smoke/typography/real-asset acceptance gate is unchanged. No renderer
changes in T01a.
