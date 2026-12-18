# H02: matched framebuffer / memory experiment

Do not merge the benchmark-only entrypoints into Stele. The H01 binaries and
tests are kept unchanged. H02 recompiles the pinned Stele commit with only an
extra scripted entrypoint; the hybrid is the H01 shell and exact H01 worker.
Both use the existing interactive page layout/compose code and Protolith
framebuffer backend, at 640×480 RGB565. No X server, no swap, no network or JS.

The diagnostic Linux 6.12.80 kernel is built from the same pinned source as
W07, with VESA and process-tree sampling enabled. Each configuration gets a
fresh QEMU system boot (-cpu 486, TCG), independent ISO and 8/16/32 MiB guest
RAM. Three launches per fixture: H01 simple linked-CSS, W07 article, W07
80-section stress, with identical visible blue/orange markers and spacer added
to the latter two. Each launch retains the document/session, presents first
page, scrolls to the bottom and back, holding each frame for 100 ms. No PNG
encoding. Actual framebuffer presentation must succeed; each composed surface
must contain >=20,000 expected marker-color pixels. These are scripted
render/present measurements, not a test of an fbdev keyboard/mouse event loop.
Stele's actual retained X11 rendering path is used via a scripted fbdev adapter,
not its different content-height --render-fb path. Hybrid currently re-runs
Weststar per scroll (intentional: measure the current design before changing it).

Phase timing (guest monotonic clock, microseconds) includes initial open/load/
paint/present or the complete scroll paint/present. Excludes validation scan and
100ms dwell; total wall time includes them. Initial phase starts inside the
program, not before exec; total wall time includes exec, all stages and dwell.
Subsequent repetitions may benefit from guest filesystem cache; QEMU TCG
timings compare implementations but are not real 486 MHz wall time.

The in-guest PID 1 samples simultaneous summed RSS of the browser and its live
descendants (10 ms sleep plus sampling overhead) and MemAvailable, and captures
wait4 max RSS, CPU and elapsed times. Summed RSS can overcount shared pages and
sampling can miss peaks; do not sum independent per-process maxima. The
minimum whole-guest MemAvailable and success under the actual RAM constraint
are especially important. H02 benchmarks contain small additional entrypoint
code; compare actual H01 production-experiment sizes from H01, not just H02.
The monitor's own memory/CPU overhead is common to both.

The artifact contains raw serial logs, kernel config and hash, fixtures and
benchmark binary checksums, and per-repetition CSV plus median summary.
Failure to boot/mount the framebuffer or missing result rows is infrastructure
or incomplete evidence, not an engine failure; 8 MiB is exploratory. A
completed run with failing marker/exit is a measured browser failure. No
release or security claim. No changes to either upstream.
