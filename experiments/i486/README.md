**Working on the 486 browser?** Start with the [integration handoff](HANDOFF.md). The original SDL project follows below.

# i486-musl experiment

Isolated from upstream main. First milestone: build genuine Weststar gfx and pinned Lexbor as static i486-musl executables with no SDL/font libraries/JS. This is NOT the full document engine; no CSS cascade, browser layout or text rendering in these probes. PNG serialization is omitted from a disposable copy of gfx-surface.c, not upstream source.

Next milestone: isolate the actual document layout/paint closure, replace ns_pango_* with bounded bitmap metrics and glyph painting, replace SDL platform services, and compile out QuickJS (not a runtime preference). Do not claim a browser build until it renders actual HTML/CSS with these dependencies removed.

CI uses Stele's pinned Monolith builder, checks ELF32/no interpreter/no DT_NEEDED, link maps and unstripped symbols, sizes, and runs qemu-i386 -cpu 486. QEMU user-mode does not measure real target RAM or timing. Full guest and real hardware measurements remain outstanding. GPL-3.0-or-later; preserve upstream attribution.

## W02 / W03

Compile the original Weststar DOM, Lexbor adapter, nscore, CSS syntax, media, calculation, property syntax, cascade and supporting HTML/XML/date code, without patching those sources. W02 checks the real DOM including implied paragraph closure, entity decoding, id lookup, and scripting-disabled noscript parsing. W03 asserts actual computed values for child and adjacent sibling selectors, specificity, !important and media query changes. These local-only probes use a single-threaded POSIX shim for clocks/environment, reject calls into URL or JS-regex services, and advertise no image support. They do not establish font, layout, paint, network, memory, or performance compatibility. New build or link failures must be investigated, not hidden by generic stubs. The 2 MB ceiling is reported for these new diagnostic binaries, not yet used as a failure gate. W01 remains independently gated.


## W04a — bitmap text, first increment

A separate backend implements a subset of the real nstext.h public API,
using Protolith's pinned 8x16 ASCII/Latin-1 glyphs and Weststar gfx.
No font libraries, no SDL, no JS. Real metrics, explicit lines, fixed-cell
word/character wrap, UTF-8 byte offsets, context/layout ownership, line
iteration, regular/bold bitmap data, synthetic italic, scaled glyph paths,
clipping. Tests check independent golden BDF rows at native size and produce
a PPM. The test is not a full Pango compatibility test or a layout engine
integration. Missing glyphs draw a box. Font families currently map to a
single monospace face. Ink extents are conservative cell bounds. Unsupported
RTL and input limits abort explicitly in this probe. Mixed-range attributes
(including embedded inline shapes), line breaking beyond basic LTR,
justification, ellipsizing, tabs customization, decorations, font features
and remaining API entry points are W04b work before native layout linkage.
No original engine code has been changed. Resource/performance testing
remains outstanding. Carry OFL.TXT and FONT-NOTICE.md with binaries.


## W04b / W05 (candidate)

Adds range size/weight/style/spacing/rise/inline shape attributes, per-line metrics, line spacing, basic tabs, alignment/indent, byte-based hit tests, elementary foreground/background and decoration painting. Existing W04a tests remain unchanged; W04b has independent range/shape/spacing fixtures. Fixed-cell LTR only: fallback font ignores family, stretch, shaping features and language; no full bidi, hyphenation, variable fonts, justification or ellipsizing (unsupported operations explicitly rejected where exercised). Attributes and text have bounded diagnostic limits; not yet an untrusted-web-ready implementation. W05 compiles upstream layout.c, paint.c (real text helpers), texture.c, anim.c and selection.c; linker GC may discard unused drawing code. The native layout probe calls ns_layout_build and checks original box geometry for blocks, padding, flex gap and text, using the actual cascade and replacement backend. Offline service boundaries reject media/image/SVG/MathML access. No fake geometry or replacement layout algorithm. W05 does not yet call ns_paint, prove paint closure, or measure target RAM/performance. All original upstream engine sources remain unchanged.


## W06 — native painter (candidate)

`out/render.bin` accepts a trusted local UTF-8 HTML file containing embedded
CSS and writes a P6 PPM, using the original HTML adapter, cascade, layout,
`ns_paint` and gfx, with our bitmap backend. No substitute painter. It
defaults to the tracked `fixtures/w06.html` at 320x160; alternatively:

    qemu-i386 -cpu 486 out/render.bin input.html output.ppm 640 480

The standalone adapter admits up to 256 KiB input, 32 stylesheets and an
800x600 viewport; these are not a full resource governor. External stylesheets
and imports are rejected; resources, network, JavaScript, SVG and MathML
remain outside this experimental profile. Do not use it on untrusted input.

CI retains the W05 tests, links W06, audits ELF/symbols/link map, executes on
QEMU 486, and runs a separate Python pixel oracle against the PPM: border,
background, flex, grid, table, adjacent golden regular/bold glyphs and second
line of text. The expected pixel positions are independently derived from the
fixture CSS, not from layout results. The artifact includes the original
fixture, rendered PPM, executable, map and licensing notices. Report binary
size against the floppy and 2 MB ceilings without hiding an overage. This
does not prove target RSS, cycle counts, general CSS conformance or a complete
browser. W07 remains real guest resource measurements and comparison against
Stele with identical fixtures.


## W07a / W07c — comparative guest harness (candidate)

Pinned baseline: Stele commit b6c7f8bbe3553d831e42b978259e194244d9fa2a,
run 47954973363, artifact 16121450620 (1492912-byte static binary,
artifact SHA-256 checked by bench/inputs.sh; expires 2027-03-08).
Monolith v0.2.0-alpha2 release ISO digest checked before extracting
/boot/vmlinuz. The guest boots that **released kernel**, with a minimal
read-only ISO9660 root and static benchmark PID 1, not the complete
Monolith live distribution. This isolates the browser engines; actual
full-distro boot and real hardware remain separate tests.

Both binaries render identical trusted fixtures at 800x480 (Stele's
fixed headless width). Each engine boots separately on QEMU TCG with
486/16 MiB or pentium/32 MiB, no NIC or swap, three fresh processes per
fixture. PID 1 mounts a bounded 3 MiB tmpfs for output, uses wait4 to
measure guest-process peak RSS and CPU time, records end-to-end guest
monotonic elapsed time, output dimensions/hash, memory availability,
return status, and deletes output after each observation. No claim of
real 66/200 MHz timings, first readable paint, or instruction counts:
QEMU TCG runs at host-dependent speed, and Stele encodes PNG while
Weststar writes PPM. File-backed resident executable pages count in RSS,
tmpfs output is separate system memory. Boot failures and OOMs are
recorded; incomplete guest runs fail the harness, not silently substitute
host numbers. Results include failed engine renders. 6/16 MiB RSS
targets are diagnostic. W07b retired instruction instrumentation,
W07d larger conformance/Acid2 and W07e LTO remain pending.

Host QEMU-user smoke renders each fixture for visual review and checks
16 independent CSS pixels on w06 at the shared viewport. Host output
checksums are compared to guest outputs. These are not guest memory or
real-hardware performance measurements. Evidence includes serial logs,
raw rows, summaries, fixture hashes, and PNG previews.

Cross-repo Actions artifact download may require a fine-grained token
with Actions read permission on Stele, added as STELE_BENCH_TOKEN to
this fork's Actions secrets. The default is the current workflow token;
if rejected, supply that token or place the original pinned binary at
out/bench-input/stele locally (manual override only checks size; record
its provenance separately). Similarly a local kernel can be supplied at
out/bench-input/vmlinuz. Run bench/inputs.sh, bench/build.sh inside the
pinned builder, then bench/run.sh on a host with QEMU, xorriso, Python
and Pillow. Benchmark implementation does not modify upstream files.


### W07 low-memory boot correction (run 11)

The initial released Monolith kernel booted on Pentium/32 MiB, and
both engines completed all nine tests there. The two 486/16 MiB
boots timed out with **empty serial logs**, before PID 1. The release
savedconfig specifies CONFIG_PHYSICAL_START=0x1000000 (16 MiB).
This is a plausible boot blocker, not a proven exclusive root cause.

Build a separate minimal diagnostic kernel from the same pinned Linux
6.12.80 source as Monolith v0.2.0-alpha2 (SHA-512 from the release
Manifest). Use a 2 MiB physical start/alignment, disable relocation,
highmem and swap, retain i486, ELF, proc, tmpfs, serial and the same
PIIX/ATAPI ISO9660 boot path. This is a different kernel configuration,
not a modified Monolith release. Both 16 and 32 MiB profiles now use
this identical low-memory build for comparability. Retain the original
32 MiB released-kernel results from run 50188339459 separately.
Capture effective config, kernel hash, build log, early serial output and
boot failures; do not substitute a larger RAM profile. Build the kernel
with bench/build-lowmem-kernel.sh inside the pinned builder after
bench/inputs.sh. The new kernel and boot path require CI verification.


## W07e — controlled optimization and allocation profiling (candidate)

Keep the W06 baseline and W07 comparison unchanged. Build and run seven
Weststar variants in the same workflow, same 486/16 MiB kernel and three
fixtures, with three fresh processes each. Baseline, row-buffered PPM IO,
layout cache disabled (NS_LAYOUT_CACHE=0), native-size bitmap path, full
-Os LTO across Lexbor/document/layout/gfx/bitmap units, and combined
LTO+IO+glyph (cache remains on). Profile is a separate diagnostic binary
with linker wraps for malloc/calloc/realloc/free; do not compare its speed
or RSS as an optimized variant. The profile reports phase-boundary guest
VmRSS/VmHWM/RssAnon/RssFile and cumulative allocation requests and callsites
per phase. Request bytes are churn, not live heap or exact allocation sizes;
internal libc calls may bypass linker wrapping, and counters add overhead.
The symbol table belongs to the precise instrumented executable.

Source inspection: layout.c has a 16 MiB measure cache (retains styles);
css.c and layout.c each retain up to 16,384 pooled objects; ns_style
stores an array of property pointers per style; Lexbor owns a backing
document after conversion because ns_node borrows strings. Both Stele and
Weststar use 4-byte framebuffer pixels, so the 1.5 MiB RSS difference is
not explained by pixel format alone. Weststar's current bitmap backend
constructs polygon paths and uses the general rasterizer for every glyph;
gfx-context.c drawer_init allocates five scratch buffers sized to clip
width. The fast path reuses the original drawer/compositor/clip, bypasses
polygon construction only for native-size upright opaque-solid OVER glyphs
under integer unit transforms, and falls back for all other cases. No
upstream files are changed; generated variants live under out/w07e.

All output must match the baseline byte-for-byte on three corpus documents
and a new edge fixture (clipping, fractional offsets, alpha, mixed text);
both glyph builds run existing independent bitmap tests and compare the
golden image to baseline. Guest checksums must also match. All binaries
are audited for static i486 linkage and banned libraries. Report exact
sizes, peak guest RSS and median elapsed/user/system time separately.
Do not auto-promote a variant. The profile phase stats and largest symbol
lists inform follow-up work (cache/pool lifetimes, parser arena ownership,
raster scratch reuse, fixed-point scaling). No claims about real-clock
486 performance, untrusted HTML safety, or correctness beyond the tests.


## W07e round two — CSS representation and lifetime experiments (candidate)

Round one verified: combined LTO+IO+glyph 1,424,820 bytes; 46/64/143 ms
geometry/article/stress in run 50198855904. The small document's CSS phase
was the fixed RSS cost (0.70 to 3.14 MiB); paint adds the expected
800*480*4 surface. Cache-off barely helped. The old allocation counts
double-counted some nested allocator requests.

The main hypothesis is the oversized ns_css_value union: even simple
lengths/keywords reserve the largest inline payload, grid tracks (24
tracks + 32 line names), transforms (8 ops with matrix3d), or gradients
(32 stops). Round two prints actual i486 sizeof values/styles/boxes/DOM
and moves those three large payloads out of the value union into separately
allocated, kind-specific storage. Capacities are unchanged. Generator
rewrites all copied source consumers, constructors, parse error cleanup,
destructor, and copy-on-write; no upstream files changed. All compiled
engine translation units share the new ABI, never old/new object mixing.
This is an experimental representation change, not a certified complete
browser ABI: unsupported upstream code paths and general memory safety
still require broader tests before adoption.

Separate candidate releases one-shot parser backing after owning DOM
strings, input source, parsed sheets and UA cache, declaration/style
memo, freed style/box pools and measure cache before allocating the
framebuffer. It opts out of incremental restyling, so do not use that
lifetime policy for a live interactive session. The combined candidate
tests both changes. CSS values are refcounted; any unexpected lifetime
assumption is a candidate regression, not something to mask.

Compare optimized baseline/lifetime/compact/both, plus two separate
non-LTO detailed allocation profiles (original and compact ABI) on the
same 486/16 MiB guest. Profile now wraps nscore allocation entrypoints,
suppresses nested allocator calls, records actual caller PCs, and brackets
author sheet parsing, UA parse, index setup, cascade preparation/walk.
Still counts requests rather than live allocated bytes; internal calls
can bypass linker wrapping. Do not compare profile timing to optimized
variants. Pixel equality across all previous fixtures plus complex
gradient, named grid tracks, invalid track parsing, transform font-unit
COW, calc and shadow fixture is mandatory; compact cascade probe also
must pass. Archive exact maps, sizes, raw logs, profile symbolization and
all guest measurements. No automatic promotion.
