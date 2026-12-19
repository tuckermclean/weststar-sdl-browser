# R00b: asset-inclusive gallery

Retains R00 as the asset-free control. Re-captures the same real sites, including
original raster images, CSS backgrounds, fonts and recursively flattened simple
CSS imports. Captures HTTP(S) resources from a bounded allowlist, hashes them,
and renders with external network disabled. Responsive img sources are reduced
to the fallback src (1x baseline), active content and inline SVG are omitted,
large HTML prefixes may be trimmed, and failed assets and imports are logged.
External SVG and fonts are preserved for Firefox but cannot be consumed by the
new Weststar raster cache. No native webfont support is claimed.

The Weststar W07e2 renderer receives host-decoded, premultiplied BGRA raster
assets through an experimental, bounded local cache (4 MiB per decoded image,
8 MiB cached texture payload per document, 240 keys). It uses the real upstream
layout and painter, not host-composited page screenshots. Host decoding is a
temporary diagnostic seam, **not evidence that native image decoding works**;
cache payload limits are not full-process RAM limits. Stele receives original
asset bytes via its existing file resource loading, no renderer patches.
Firefox runs as a reference with original image/font bytes, not a live full JS
site. Native rendering is under QEMU -cpu 486 inside a restricted offline
container. Static ELF/link audit still excludes fontconfig/HarfBuzz etc.

A synthetic foreground image and CSS background each have an independent pixel
oracle. Firefox and the new Weststar cache must pass both; Stele's asset samples
are reported as evidence, not a gate. Real pages still report failures without
claiming conformance; the gallery gate requires a Wikipedia and asset-bearing
Zen Garden reference plus the original geometry smoke.

CI saves screenshots, logs, capture manifests, hashes, and reference resource
responses; raw third-party graphics/webfonts are not redistributed in public
artifacts. A new capture may differ from the earlier R00 bytes. Consult original
source URLs and their separate licenses. These are experimental rendering
capability measurements, not complete live browsing, actual 486 performance,
or proof of an 8 MiB runtime footprint.

Reference isolation: browser automation uses JS internally, but website scripts
are blocked by sanitization and a restrictive replay CSP. Each reference page
runs in a separate process group, with a 60-second absolute watchdog and
incrementally persisted results. The native i486 build and rendering run before
the reference so a stuck reference cannot prevent native evidence.
