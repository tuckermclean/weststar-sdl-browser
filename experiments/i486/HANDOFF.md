# Weststar on a 486 · start here

The experiment reached a usable static reading browser. The next job is to make
it maintainable as a browser in its own right. Keep the verified program as a
control while turning the build-time modifications into ordinary source.
The project owner wants comfortable browsing on a real 486 budget, with the
page's CSS, text, images and controls intact. A fast screenshot that leaves the
user waiting to type, scroll, zoom or go Back fails that goal.

**Start from `i486-experimental-baseline`.** A tag checkout is detached.
Create a working branch from the tag. Check that `rust-renderer/m44` is
present under `experiments/i486`. A clone that cached the M43 tag can
compare it with `git ls-remote --tags origin 'i486-experimental-baseline*'`
and fetch the updated tag into a new branch without overwriting local tags.

```sh
git fetch origin refs/tags/i486-experimental-baseline
git switch -c my-i486-work FETCH_HEAD
```

The top-level SDL instructions describe the parent project. Older milestone
READMEs describe the browser at that milestone. For conflicts use M43's
build and the code it assembles, then the recorded measurements.

1. Run `python3 experiments/i486/replay-baseline.py` from the repository root.
   Python 3 alone can reparse the serial traces, reproduce the archived JSON
   byte for byte and check 27 navigation and memory observations. This
   exercises the profiler on recorded data. It also checks the four M44
   traces, guest timings, memory samples and frame hashes. Live execution
   needs the inputs below.
2. Read [the decisions and dead ends](DECISIONS.md), then the
   [source map and integration plan](INTEGRATION.md). Follow milestone links
   for individual fixes. The numbers refer to experiment directories, not releases.
3. Use [M43](rust-renderer/m43/README.md) for a fresh build, disc and VM,
   [profiling](rust-renderer/m43/PROFILING.md) for the counters and controls,
   and [the regression script](rust-renderer/m43/regressions.sh) for the
   current automated coverage. No earlier chat, working directory or comparison
   CD is needed to understand the work.
4. Use [M44](rust-renderer/m44/README.md) for the 16 MiB boot, low-memory
   measurements and live [Wikipedia with htop](rust-renderer/m44/evidence/monitor/16/wikipedia-htop.png).
   It adds a separate boot path without changing the M42 browser.

## What is frozen

M42 supplies the last browser changes. M43 makes that program reproducible,
exercises the actual CD payload and records the machine and profiling contract.
The provenance below identifies the original build that passed both workflows.
The handoff commit adds documentation, evidence and offline replay. The original
build's SOURCE_COMMIT identifies the measured source even after the tag moves.

Measured source `9ad17b98f46af7e51724241fe1651da360b47727` · [M24 control](https://github.com/tuckermclean/weststar-sdl-browser/actions/runs/51656850126) · [M25 reading CD](https://github.com/tuckermclean/weststar-sdl-browser/actions/runs/51656850159)

Under Linux use the [clean build instructions](rust-renderer/m43/README.md)
in a new checkout. The authoritative binary is `out/i486-cd/weststar`,
copied from `out/m35/stele-bitmap` by the reading build. M25 also builds the
older incremental control. Compare the staged file and the bytes extracted
from the disc with [the manifest](rust-renderer/m43/evidence/files.sha256).
The [ISO digest](rust-renderer/m43/evidence/iso.sha256) applies to the
normalized M43 disc only. The Actions workflow builds two discs and checks
the extracted inputs. Earlier CDs and artifact names can select older zoom.

**On the M43 CD** run `/weststar/start` at the guest shell. It sets up fb0
at 800×600, 16 bpp and Xfbdev on :0 when needed. An existing X session
skips that setup. The final program is `/bounds42/weststar --x11 file:///weststar/index.html`.
Use S3 Trio64V2/DX in the [saved 86Box configuration](rust-renderer/m43/86box.cfg).
For the original display path see [the launcher](rust-renderer/m43/start).
The 8-bit palette issue also affected the terminal. RGB565 is the verified path.
The saved configuration defaults to 16 MiB. Use the RAM override in the driver for 32 or 64 MiB.
A 32 MiB guest reported 23,188 KiB usable after kernel reservations.
Use MemAvailable for pressure decisions.

**Input availability matters.** The source build fetches pinned Stele and a
builder image. The disc additionally needs Monolith, the recorded replay and
the packaging tools. The [fetcher](rust-renderer/m43/fetch-inputs.sh) accepts
cached inputs and otherwise tries the original release and M12 Actions
artifact. Actions retention can expire. If the download fails, supply the
matching guest.ext2 or guest.ext2.gz, or the pinned replay.tar.gz for disc
assembly. A replay archive alone does not satisfy the debugfs example.
Check the manifests before use. Preserve the original cache privately.
A new capture needs a different baseline. BIOS, ROMs and seed NVR are
external machine inputs. Historical scripts under [period](rust-renderer/m43/period/)
record the old VM conventions, including absolute guest paths and comparison
discs. Use M43 for the standalone reading CD. Trusted offline documents are
the test environment. Network access uses `--trusted-network`. Use disposable
credentials on loopback for form tests. Treat this as a static reader with
partial standards coverage and no JS execution.

## M43 on the DX2-66

86Box held clock, interpreted DX2-66, 800×600 RGB565, 800×434 content, swap
off, M15 profiling. The original rebuild and two clean checkout runs used
fresh boots. All nine corresponding viewport frames matched in the comparison.
Archived logs use LF line endings and omit trailing whitespace. The two checkout traces omit the local evidence path. The
[rebuild frames](rust-renderer/m43/evidence/32/) serve as the visual reference.

| Trial | First band / final (s) | Four Page Downs (s) | 125% (s) | Peak VmHWM / minimum available (KiB) |
|---|---|---|---|---|
| [Rebuild 32 MiB](rust-renderer/m43/evidence/32/serial.log) | 20.727 / 24.240 | 3.777, 4.231, 3.082, 2.914 | 17.383 | 10140 / 7148 |
| [Checkout 32 MiB](measurements/checkout-32.log) | 20.392 / 23.908 | 3.777, 3.828, 3.085, 2.911 | 17.391 | 10080 / 7200 |
| [Checkout 64 MiB](measurements/checkout-64.log) | 20.309 / 23.828 | 3.745, 3.947, 2.875, 3.152 | 16.866 | 10844 / 38036 |

The [action table](measurements/dx2-control.tsv) separates milliseconds
from injected input to the marker and microseconds on the browser's own
timers. Launch includes X startup. A first band can contain holes. Final
presentation can precede deferred image work. Wait for settled pixels.
After Wikipedia, four scrolls and zoom, the driver opens a local launcher,
follows its file link and goes Back. The 2.045 s rebuild Back includes
reconstruction after the preview appears. The trace also records the
instant preview. This measures a different page from Wikipedia.

The [M43 16 MiB boots](rust-renderer/m43/evidence/16/) reset after the
loader, before serial output. The lowest demonstrated configuration for
this disc on the DX2-66 is 32 MiB. The previous handoff is preserved at
[`98b3eb13`](https://github.com/tuckermclean/weststar-sdl-browser/tree/98b3eb13dcd7d11615818d81418cbe9c6a4543a7).

## M44 on QEMU's 486 CPU

The [boot headers](rust-renderer/m44/evidence/headers.txt) put the original
kernel's minimum initialization address at 16 MiB. M44 starts at 1 MiB,
mounts the CD directly and opens the frozen i486 article automatically.
The [plain CD](rust-renderer/m44/evidence/plain/payload.sha256) uses the
same Weststar bytes and article with no swap. QEMU TCG with standard VGA
completed the article, four Page Downs and 125% zoom at both 16 and 32 MiB.
All six corresponding frames matched. The S3 and DX2-66 path remains untested
with this kernel. Use M43 for held-clock timing comparisons.

| Plain M44 run | First band / full frame (s) | First Page Down (s) | Highest sampled browser VmHWM / lowest MemAvailable (KiB) | Last sampled browser major faults |
|---|---:|---:|---:|---:|
| [16 MiB](rust-renderer/m44/evidence/plain/16/serial.log) | 1.012 / 1.240 | 10.386 | 8108 / 296 | 39632 |
| [32 MiB](rust-renderer/m44/evidence/plain/32/serial.log) | 0.801 / 0.946 | 0.154 | 11220 / 14756 | 46 |

The [monitor CD](rust-renderer/m44/evidence/monitor/stats.sha256) recorded
a separate navigation. Its 16 MiB screenshot shows 1.521 s to first band
and 1.879 s to first full frame. Images may arrive later. Use the
[per-run timings](rust-renderer/m44/evidence/timings.csv) to identify the
disc and memory size. These are individual guest measurements.

## Where to resume

Begin by reproducing the control and exposing the assembled sources as
described in [integration](INTEGRATION.md). The highest-value performance
question is how to shorten the wait for the first readable text and reflow.
On the rebuild, acquiring HTML and sheets took 4.49 s, cascade 5.65 s and
layout 7.31 s before a 20.73 s first band. At zoom, cascade and layout
alone took 5.68 and 6.56 s. Start with those costs and preserve the reversible
painter experiments. See the [page events](rust-renderer/m43/evidence/32/pages.jsonl).
A fresh matched Dillo warm run, more responsive long engine phases and
a page profiler window remain open. Continue on the experiment branch until the owner names the destination for the standalone browser.
