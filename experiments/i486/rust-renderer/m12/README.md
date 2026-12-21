# M12 — Dillo reference baseline

M11 is deliberately unchanged. Its 1,482,420-byte stripped executable is an
offline renderer worker, not a complete browser. Its prepared BGRA assets and
host-paced QEMU times cannot be directly compared to a complete Dillo install
on physical hardware.

M12 first establishes a fair reference using Dillo 3.3.0, a pinned Buildroot
2026.08 revision, true i486 musl target, Xvfb, and the subset of the same replay
pipeline's ordinary HTML, CSS, compressed images and fonts. The source capture
must say ready; every replay file is hashed and no BGRA is served. New Wiki
capture bytes can differ from M11, so do not compare old runs unless hashes match.

* Native calibration on x86-64: fresh browser process per trial, three repetitions
  per page, fullscreen 800x480, navigate from ready blank document via dilloc.
  First changed region is a sampled candidate (review the frame; not a claim of
  readable content). Ready and visual stability are separate. Record attempted
  scrolling, browser-only RSS, request log, frames at first/change/final and
  Chromium JS-off appearance. Network namespace restricts rendering to loopback.
* i486: actual cross-compiled stripped Dillo and recursive ELF closure, CPU-486
  user-mode version smoke, then no-network QEMU system boots at 64 MiB and 16 MiB.
  Render normal HTTP bytes inside the guest via Xvfb and capture guest framebuffer
  plus browser and X server RSS. 64 MiB is the smoke gate; 16 MiB is exploratory.
  The guest does not simulate historical timing. No performance victory is claimed.
* Sizes: main browser executable, supporting browser ELF, resolved linked
  runtime (deduplicated), target filesystem bytes. No size claim for M11 as a
  full browser. X server, OS, fonts, external helper executables and dlopen
  modules are not part of the ELF-only number; the full target filesystem is
  separately counted. The native size is not an i486 size.

## Next gate: actual 86Box timed reference

Use the cross root filesystem and 486 kernel from the guest artifact. Add
a BIOS-bootable legacy IDE disk and confirm the configured CPU, clock, cache,
RAM and SVGA mode from 86Box machine info. Target initially 486DX2-66, 16 MiB
and 800x480 document viewport; test 8 MiB next. Use 86Box automation held mode,
emulated clock and frame recording to time a blank-to-document navigation
and an equivalent scroll. The QEMU artifact is not yet an 86Box bootable disk.
The actual 86Box comparison remains open until a timed run succeeds.

A victory requires the same machine/RAM, exact published replay hashes, same
normal encoded asset inputs, same viewport and comparable usable browser
functionality. Compare first readable content (review frame), completion,
scroll latency, documented fidelity against JS-off reference, and full browser
deployment closure. Do not award a win for a smaller offline worker, a skipped
image, missing stylesheet, error document, or a host-paced timing.
