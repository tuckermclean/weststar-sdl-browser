# M04 — Persistent viewport scrolling

M03c showed that a swapless 16 MiB Linux/i486 guest could render the bounded
Wikipedia Intel 80486 page pixel-exactly using 128-row primary ARGB32 strips.
The 128-row painter was exact on 234/236 viewports; the two existing
filter/transform rounding discrepancies are not hidden or fixed by M04.

This experiment holds a parsed, styled, laid-out static document alive in a
single worker, preserving width, height and all engine objects. It does not
change the M03c paint algorithm or add dependencies. The normal initial HTML
and CSS callback protocol remains; the persistent binary accepts only
paint mode (-1 -1). After each READY header and exact RGB888 framebuffer,
the worker releases all four primary strip surfaces and emits
`IDLE <frame-number> <clamped-scroll>\n`. The caller then sends
`SCROLL <0..20000>\n` or `QUIT\n`. No network, navigation, hit testing,
resizing, relayout, JavaScript, incremental scroll blitting or full GUI is
implemented in this experiment. The renderer repaints the entire viewport
from its retained layout each time. A bounded 4 KiB buffer in the guest PID 1
streams and checks CRCs without keeping any framebuffer in memory.

* 17 frames per guest session: small scrolls, deep offsets, bottom clamping,
  repeated return to the top. One worker PID throughout.
* 12 guest documents + 3 instrumented counterparts in a roomy 128 MiB
  swapless real Linux/i486 guest. Stage logs prove one parse/cascade/layout
  and all 68 strip allocations.
* Two independently booted 16 MiB guests run Wikipedia first, then blank.
  A third separate 16 MiB run instruments Wikipedia (diagnostic only).
* Exact persistent-vs-fresh-band parity on 227 sessions / 947 frames in
  the network-disabled i486 replay container, comprising all 215 previous
  regression documents and the 12 exact guest replays. Compare full-height
  output independently to retain visibility into pre-existing strip defects.
* Per-frame CRC, geometry, cumulative CSS count, idle RSS/anonymous/PSS,
  HWM, available guest memory and monotonic elapsed time. Wait4 verifies
  whole-session peak RSS and clean exit; no host RSS conflated with guest RSS.
* Gate: all host and roomy guest persistence checks exact, all roomy stage
  phases correct, both plain cold trials exact and complete, and at most
  256 KiB additional anonymous RSS on repeated top-offset revisits after
  the full traversal (Wikipedia). This is a short stability threshold, not
  proof of a universal leak bound. Preserve raw data even on failure.

PNG screenshots capture the persistent Wikipedia session at each requested
offset. Time includes the streamed output; physical 486 timings are not
inferred from QEMU. No modification to M03c's strict full-frame gate.
