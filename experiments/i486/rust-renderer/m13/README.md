# M13A — one static Rust shell, current Weststar C engine

Incremental integration gate, not the 86Box shootout or CD release. The old H01
adapter spawned a fresh worker per render/hit. This experiment retains the M11
DOM/styles/box tree inside the Rust process. No process protocol, no Rust
document layout engine in the render path. Use Stele's pinned fetch, decoders,
history, address editor, chrome, protolith X11/fbdev presentation. The C ABI has
one live document (legacy engine globals); resize reopens it. Rust owns network
and decode; CSS/images returned by a synchronous callback are copied before
the next callback. C owns and destroys its cache, boxes, styles, DOM. The C
renderer still paints 128-row bands. The H01 interactive X11 shell and one-shot
fbdev entrypoint are retained; interactive fbdev/CD packaging are next after
the unified binary works. No changes to Stele main.

M11 used host-decoded file-backed pixels; that can't survive a read-only CD
browser on arbitrary URLs. This initial adapter retains bounded in-memory
textures (6 MiB total, 4 MiB individually; decoder cap 1 megapixel). This is
probably larger than M11's RSS, and performance/memory must be remeasured.
GIF first frame only, @import omitted, relative resource URLs resolve against
document rather than the stylesheet, no SVG/MathML/etc beyond the explicit
offline boundaries. A returned failure is not a fidelity pass. Trusted replay
only; Rust doesn't make the C renderer a sandbox. HTTPS still delegates to an
external OpenSSL helper in Stele, so the controlled benchmark is HTTP; that
runtime closure must be counted later. Caps are not a guarantee of safety
against untrusted documents. Existing M11 bitmap font atlas and metrics are
unchanged for the parity gate; no new font generation scheme. Existing native
bitmap font selection is separate work.

## Gates

* Frozen M11 C object graph and old worker.
* Pin Stele at b6c7f8bbe3553d831e42b978259e194244d9fa2a.
* One stripped ELF32 static executable, no INTERP or NEEDED; report actual
  size and delta vs M11, including any miss of the 1,474,560 B target.
* CPU-486 user-mode run. HTTP replay uses actual PNG/JPEG/GIF encoded input;
  assert pixel colors (including CSS), fetch counts, persistent scrolling,
  close/open across multiple documents, pixel parity vs exact M11 on an
  image-free inline-CSS page. Record screenshots and logs.
* Run four exact M12 replay pages when available; explicitly record failures,
  omissions and actual images. The smoke gate is separate from the exploratory
  full corpus. No historical timing claims, no Dillo win for this step.

Next: fix any real integration defects, avoid full image retention, switch the
font adapter to existing bitmap font assets after preserving the baseline,
add interactive fbdev input and a minimal ISO/SquashFS guest with actual
encoded network replay. Then measure against Dillo in 86Box.
