# S01 — Southstar under the Monolith i486 floor

This branch is independent of H01/H02. Upstream Southstar is pinned to
`57993309651f6f57930274555ff85f6f0fda8190` (1.0.14-dev). The same Monolith
cross GCC, libc, CPU target, Linux diagnostic kernel and H02 local page fixtures
are used. Southstar requires a newer Rust compiler than the Monolith builder
ships; pin nightly-2026-12-13 with rust-src, and record its version.

**S01 is not a browser or an Acid2 test.** It is a dependency cut and native
parser/DOM/cascade viability gate before undertaking layout and painting.

- S01a: upstream html5 crate, small TreeSink, no JS/GPU/UI/network/font stack.
  Correctness gate includes HTML5 implied tbody, foster parenting, entity
  decoding, and template handling.
- S01b: upstream html-parser, DOM, CSS and media query crates. CSS is taken from
  local style elements in source order. The test checks specificity, a custom
  property, inheritance, and a viewport-dependent rule. No external assets.
- In the isolated copy, replace imported 64-bit atomic counters by mutex-backed
  serialized counters; never enable CMPXCHG8B on the 486 target. The shim is
  deliberately scoped to these counters; it is not a general SeqCst atomics
  implementation. Inspect logged patched paths and disassembly suspects.
- Only the GLib link name is redirected to an explicitly small libc shim;
  unexpected reachable GLib calls cause undefined-symbol errors instead of fake
  success. Conversion uses musl iconv and is outside UTF-8 fixture scope.
- Both actual static ELF32 binaries have no dynamic dependencies. Native link
  maps, symbols, Cargo dependency trees, binary sizes, hashes, self-test logs and
  full-system guest serial output are retained. QEMU user-mode -cpu 486 checks
  expected behavior. Full-system 486 guests use no swap, 640x480 RGB565 and
  identical 8/16/32 MiB H02 memory profiles. Each stage has 3 launches on each
  fixture. Sampler tests timer functionality and holds retained data for 100 ms.
  16/32 MiB must pass; 8 MiB is exploratory. Incomplete evidence fails the gate.

Timings measure parse and stylesheet/cascade only, not layout, painting,
networking or actual 486 MHz. RSS is sampled process tree RSS, not PSS. The
parser sink differs from the native DOM, so subtracting the measurements is
not an exact component cost.

The next cut, S02, must retain native Southstar layout algorithms and replace
their dependencies on the paint/text/image/net layer with explicit interfaces
and the known Protolith bitmap backend. The dependency closure JSON in S01
identifies the paths pulling in Boa, GLib, Cairo, the font stack, etc. A tiny
handwritten alternative renderer would not count as native Southstar. Once
the native box-tree and paint path work, run H02-sized framebuffer and Acid
fixtures against Weststar and Stele, including the actual rendering results.

See .github/workflows/southstar-i486.yml for the sole S01 push-triggered job.
No production or Weststar hybrid branches are modified.
