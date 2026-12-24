# Experimental baseline for the i486

This is the last measured reading browser. The integration target is
`experiment/rust-renderer-i486`. Keep the source patches, driver, test inputs and
counter contract together when moving the implementation to its own tree.

* [Boot evidence and verified hashes](evidence/) and [page profiling](PROFILING.md)
* [Discs from source or an Actions artifact](#clean-rebuild)
* [DX2 and cache-pressure runs](#guest-reproduction)

## Boot result

The original M42 comparison CD and the independently assembled CD both failed
a cold boot at **16 MiB**. The **[loader](evidence/16/boot-20448.png)** ran,
then the guest returned to [POST showing 16,384 KiB](evidence/16/boot-30948.png).
The guest produced zero serial bytes through 180,948 emulated ms and stayed at
the [BIOS prompt](evidence/16/boot-timeout.png). The failure precedes the
browser. [M44](../m44/README.md) inspects the original header and boots a
separate reduced-kernel CD at 16 MiB on QEMU. The following measurements
remain the original 86Box controls.

**32 MiB is the lowest verified configuration here.** Same DX2-66, S3
Trio64V2/DX, 800×600 RGB565, 800×434 document viewport, no swap, stock
Monolith kernel. Linux reported 23,188 KiB usable. Peak browser VmHWM
across the samples was 10,140 KiB. Minimum sampled MemAvailable was 7,148 KiB.
These numbers describe one held-clock 86Box trial, with normal image loading
and M15 profiling. See the [three-run comparison](../../HANDOFF.md)
for the independent checkout results. Check the [serial trace](evidence/32/serial.log) and
[page events](evidence/32/pages.jsonl).

| Check | Measured guest time | Evidence |
|---|---:|---|
| Frozen Wikipedia first band / complete presentation | 20.73 / 24.24 s | [first](evidence/32/first.png) |
| Four Page Downs | 3.78 / 4.23 / 3.08 / 2.91 s | [fourth](evidence/32/down4.png) |
| Zoom to 125% | 17.38 s | [zoom](evidence/32/zoom.png) |
| Follow the offline test link | 2.38 s | [linked page](evidence/32/link.png) |
| Back with a retained screen and history | 2.04 s | [restored](evidence/32/back.png) |

Times use the browser's final-present or scroll-present timers, in emulated
time. First presentation measures the first uploaded band. The stages can
overlap. After the Wikipedia trial the driver enters a second local page
in the same process, clicks its file link, and verifies the destination and
Back. Back restores this test page. Its marker includes the completed
repaint after the saved screen appears. Serial Result times include input
injection and, for first launch, X startup. Keep those separate from the rows
above. Advance the deferred images before any settled-frame pixel comparison.

## Clean rebuild

Use a fresh clone of the baseline tag on Linux x86-64, with at least 5 GiB free.
The candidate is `weststar-i486-cd/weststar` in the **M25** job. The workflow
retains the incremental control, stages the reading binary, runs the
[regression gate](regressions.sh) on its exact bytes and verifies SHA-256
before and after. It assembles two discs, requires byte equality, and reads
back the CD executable, replay and Acid2 from each finished ISO. The
artifact includes the source revision, executable and Acid2 checksums,
tool manifest, CD hash and a sample trace. Keep ISO and replay copies in
your own storage. Public source history carries the input digests and scripts.

```sh
git clone --branch i486-experimental-baseline --single-branch \
  https://github.com/tuckermclean/weststar-sdl-browser.git weststar-baseline
cd weststar-baseline
d=experiments/i486/rust-renderer/m43
sudo apt-get install curl gh git e2fsprogs dpkg python3 liblz4-1 libzstd1 libacl1 libreadline8t64
```

Choose either source inputs or the verified Actions package. Source builds
require Docker, the digest-pinned builder in [build.sh](build.sh), the pinned
Stele checkout, Liberation fonts, `python3-pil`, `xfonts-75dpi`, `xfonts-100dpi`
and `pcf2bdf`. The script creates a disposable Stele checkout. It refuses a
dirty tracked tree or an existing Stele/output directory. The old bitmap
control and kernel replay are unnecessary for compilation.

```sh
"$d/build.sh"
# Or, with a fresh output directory, use the tag's successful M25 run:
# gh run download RUN_ID -n weststar-i486-cd -D out/i486-cd
# chmod 755 out/i486-cd/weststar
(cd out/i486-cd && sha256sum --strict -c SHA256SUMS)
cmp out/i486-cd/weststar out/m35/stele-bitmap  # source path only
(cd out/i486-cd && sha256sum --strict -c ../../"$d/evidence/files.sha256")
```

The [hash record](evidence/files.sha256) names files relative to
`out/i486-cd`. The original Monolith ISO is a pinned upstream release.
The replay is a frozen M12 test corpus. Save `inputs/` independently because
GitHub expires run artifacts. A clean clone accepts a saved `guest.ext2`,
its gzip stream, or the smaller verified `replay.tar.gz`. The inputs script
uses GitHub CLI with Actions read access for the original M12 archive when
no local copy exists. All paths use the exact same per-file manifest. An
expired run requires the archived input. No fresh web capture is substituted.
This CD starts from the upstream OS and contains the candidate, static
fixtures and launcher. The old stack of comparison ISOs is unnecessary.

```sh
"$d/fetch-inputs.sh" inputs
"$d/disc.sh" out/i486-cd inputs weststar.iso
sha256sum -c "$d/evidence/iso.sha256"
```

Use the x86-64 Debian tools pinned in [disc-packages](disc-packages). The
script downloads, verifies and unpacks them under the input cache. Retain
the .deb files to rebuild offline. The ISO uses a fixed SquashFS timestamp,
normalized modes and ownership, fixed volume dates and a volume-derived
GPT GUID. Both replaced Rock Ridge directory entries have fixed owner
and group 1000 so a runner with UID 1001 gets the same bytes. The guest
payload belongs to root. The older staged disc with UID 1001 used the
same executable. Its ISO digest differed because of these two entries.
Run `/weststar/start` in the booted guest, or launch a local URL with
`/weststar/start file:///weststar/corpus/wikipedia-486/index.html`.
Inside a running X session the CD executable is `/bounds42/weststar`.
Use trusted offline fixtures for this experimental renderer.

## Guest reproduction

The hardware profile is [86box.cfg](86box.cfg). Use the 86Box 7.0 automation
build with the interpreted 486 core and a held emulated clock. The recorded
86Box and ROM source revisions are in [toolchain.txt](evidence/toolchain.txt).
Supply a directory containing `emulator/src/86Box`, compatible `roms/` and a
writable `reading35/` directory. Use the matching saved HOT-433A NVR directory
as `NVR_SEED` to replay the original POST and key times. BIOS images and
NV storage are machine inputs. The wrapper creates a new VM for every run.
Use the same machine profile when changing only the RAM size. A boot timeout
returns a failure and records the display. The script exits at the first
unmatched browser event and retains the last frame and diagnostic trail.

```sh
export NVR_SEED=/path/to/seed/nvr
"$d/measure.sh" /path/to/benchmark weststar.iso 16
"$d/measure.sh" /path/to/benchmark weststar.iso 32
"$d/measure.sh" /path/to/benchmark weststar.iso 64
```

For QEMU install qemu-user, python3-pil, xauth, Xvfb, xdotool, x11-utils
and x11-apps. Keep a normal writable replay tree from the pinned guest image.
Use the same loopback-only namespace as the workflow. The script tests
startup feedback and progressive images, CGI controls and resizing,
memory pressure and offline history, CSS overlap and order, scroll parity
and interruption, text zoom and SVG, Acid2 state changes, reversible edge
smoothing, paint damage, hover and form focus. It reads the checksum again
after the last probe. Every test accepts the very same staged binary.

```sh
mkdir -p out/replay
debugfs -R 'rdump /corpus out/replay' inputs/guest.ext2
sudo unshare --net -- bash -ec '
  ip link set lo up
  exec runuser -u "$1" -- bash "$2/regressions.sh" out/i486-cd out/replay/corpus out/reading-checks
' _ "$(id -un)" "$d"
```
