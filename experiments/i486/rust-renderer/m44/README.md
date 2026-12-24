# M44 · Weststar on a 16 MiB 486

Boot **weststar-16m.iso** from a BIOS PC with 16 MiB, an i486DX or DX2, one
ATAPI CD drive (secondary master), an AT keyboard and 800×600 RGB565 video.
Use a fresh cold boot. The machine starts the frozen Wikipedia i486 article
automatically. Leave the disc mounted. Page Down scrolls. Ctrl+Plus zooms.
There is no swap, network, hard disk dependency, initrd or installation step.
Use this for trusted local content only.

## Archived evidence

Run `python3 experiments/i486/replay-baseline.py` from the repository root.
The offline check includes the M43 reference and all four M44 runs.
It checks the saved measurements and frames without launching an emulator.

| Run | Boot media | 16 MiB | 32 MiB |
|---|---|---|---|
| [Plain](https://github.com/tuckermclean/weststar-sdl-browser/actions/runs/51674349986) | [Hashes](evidence/plain/payload.sha256) | [Trace](evidence/plain/16/serial.log) · [Frames](evidence/plain/16/) | [Trace](evidence/plain/32/serial.log) · [Frames](evidence/plain/32/) |
| [Monitor](https://github.com/tuckermclean/weststar-sdl-browser/actions/runs/51675610837) | [Hashes](evidence/monitor/stats.sha256) | [Trace](evidence/monitor/16/serial.log) · [Screen](evidence/monitor/16/wikipedia-htop.png) | [Trace](evidence/monitor/32/serial.log) · [Screen](evidence/monitor/32/wikipedia-htop.png) |

[Kernel build](https://github.com/tuckermclean/weststar-sdl-browser/actions/runs/51673882908)
· [config](evidence/kernel/linux.config) · [headers](evidence/headers.txt)
· [guest microseconds](evidence/timings.csv) · [frame digests](evidence/frames.sha256)

The logs use LF and omit trailing whitespace. The PNGs retain the original
capture bytes. The ISO hashes identify these two runs. Compare kernel,
browser and corpus digests separately when rebuilding. The CD images and
replay inputs stay outside Git. The three M44 workflows live under
[.github/workflows](../../../../.github/workflows/). Their push triggers
target `experiment/i486-16m`.

## The 16 MiB boot constraint

The original Monolith v0.2.0-alpha2 Linux 6.12.80 image specifies 0x1000000
as its physical base. In Linux's [32-bit compressed startup](https://github.com/gregkh/linux/blob/v6.12.80/arch/x86/boot/compressed/head_32.S)
the aligned load address is clamped from below to LOAD_PHYSICAL_ADDR even
when relocation is enabled. The image's init_size is 0x9ce000. Its lowest
initialization interval is [0x1000000, 0x19ce000), entirely outside 16 MiB.
This suffices to rule out a normal 16 MiB boot. We didn't single-step the
previous reset. M44 starts at 0x100000 and uses 0x43d000 bytes to initialize.
The original 1,140,347-byte initrd is also gone. The new kernel mounts
the Rock Ridge CD directly at /, with static BusyBox, TinyX Xfbdev and the
Terminus fonts from that same release. Only /tmp and virtual filesystems
are writable. The browser and replay inputs keep their M43 hashes.

## Verification

[Full-system test](https://github.com/tuckermclean/weststar-sdl-browser/actions/runs/51674349986)
with QEMU TCG, PC, 486 CPU, standard VGA and no NIC. Six settled 800×600
captures matched byte for byte across RAM sizes (article with photos,
four Page Downs and 125% zoom). These are one run per configuration.
The browser reports elapsed microseconds in the guest. QEMU does not time
a real DX2-66. The first frame precedes some deferred image updates.

| Plain CD | 16 MiB | 32 MiB |
|---|---:|---:|
| Linux MemTotal (KiB) | 12028 | 28272 |
| Lowest sampled MemAvailable (KiB) | 296 | 14756 |
| Highest sampled Weststar VmHWM (KiB) | 8108 | 11220 |
| Last sampled Weststar major faults | 39632 | 46 |
| First band (ms) | 1012 | 801 |
| First full frame (ms) | 1240 | 946 |
| Page Down 1–4 (ms) | 10386, 8531, 4525, 1787 | 154, 149, 105, 96 |
| Zoom to 125% (ms) | 2895 | 557 |

At 16 MiB the file-backed part of Weststar's RSS contracts sharply. The
large major fault count and slow Page Downs point to repeated reads of
evicted pages from the CD. File-backed pages can be evicted with swap off.
Samples are taken every five guest seconds and may miss brief changes.

## Screenshot CD

Boot **weststar-stats.iso** with the same QEMU command below, changing
only the ISO filename. Leave the browser at the top of the article for
the capture. Wait for the lower panels to appear and refresh. Use the
plain ISO for scrolling measurements. Both discs have the same browser,
kernel and corpus. The Monolith release supplies htop and st.

[The diagnostic run](https://github.com/tuckermclean/weststar-sdl-browser/actions/runs/51675610837)
captured the real display in QEMU. At 16 MiB the guest reported 255 ms for
HTML and stylesheets, 372 ms for cascade and 443 ms for layout. It presented
the first 128 rows at 1521 ms and the first full frame at 1879 ms. Those
last two figures are elapsed milestones from navigation start. Do not add
them. The image in the capture includes later image updates. The terminal
panels start after the first frame. This boot is independent of the plain
test above, with different logging, startup work and host scheduling.

At 16 MiB, htop reports 11.7 MiB because Linux MemTotal is 12028 KiB after
reservations. Two st windows exhausted this guest in an earlier trial.
Here htop runs on tty2 and the profile summary on tty3. A small i386
program mirrors the live console cells onto the bottom 120 pixels of
the framebuffer once a second, using the CD's 8×16 Terminus ASCII glyphs.
It assumes 800×600 RGB565, 1600 bytes per line. This mode adjusts the
guest low memory reserve to 160 KiB and CD read-ahead to 16 KiB after
loading the page. The 32 MiB diagnostic boot uses two st windows instead.
Neither mode modifies the browser. The controls have no monitor panels.

![QEMU 486 with 16 MiB, the replayed article, htop and guest timers](evidence/monitor/16/wikipedia-htop.png)

## 86Box

Use the M43 HOT-433A machine, 486DX2-66, 16384 KiB, S3 Trio64V2/DX PCI,
and ATAPI 1:0. Set the BIOS to boot the CD. Press F1 for the empty floppy
warning if prompted. ISOLINUX defaults to the graphical boot. With a
VBE mode problem hold Shift during ISOLINUX and enter `s3` to use the
native S3 driver without a BIOS graphics mode. COM1 logs at 115200 8N1.
The QEMU run verified VESA. The S3 path and the optional driver below
still need the external 86Box setup, ROMs and NVR.

For the automation-enabled emulator and saved NVR described in M43, use
the plain CD with the following command from the repository root.

```sh
d=experiments/i486/rust-renderer/m44
NVR_SEED=/path/to/nvr bash "$d/measure.sh" /path/to/benchmark /path/to/weststar-16m.iso 16
```

## Reproduction

Run this on a host with QEMU installed, from the directory with the ISO.
Leave the graphical display enabled. In the graphical window, move the
mouse out of the way once the browser opens.

```sh
qemu-system-i386 -machine pc,accel=tcg -cpu 486 -m 16 -vga std \
  -nic none -boot d -cdrom weststar-16m.iso -serial file:guest.log -no-reboot
```

To verify the measured build, compare the SHA-256 digests of the ISO,
kernel and browser with the evidence. To rebuild, use a fresh checkout of
`i486-experimental-baseline`
on x86-64 Ubuntu 24.04. The three M44 workflows under .github/workflows
list the exact packages, commands, dependencies and test steps.

* `kernel.sh` verifies the kernel.org 6.12.80 tarball by SHA-512 and builds
  an i386 tinyconfig derivative. The resulting bzImage is a BIOS PC kernel
  with no module loader. Its full config is archived above.
* `disc.sh` expects out/kernel from that build, out/cd from
  [the M43 CD build](https://github.com/tuckermclean/weststar-sdl-browser/actions/runs/51665229895)
  and out/inputs with the [M12 guest.ext2](https://github.com/tuckermclean/weststar-sdl-browser/actions/runs/50819844134)
  and Monolith ISO. See ../m43/fetch-inputs.sh and ../m43/*.sha256.
  `monitor.sh` adds the diagnostic tools to the staging directory after the
  plain ISO has been written. Run each build in an empty output tree.
* `smoke.py` and `monitor.py` each take a RAM count of 16 or 32. They
  expect their respective CDs in out/ and a fresh evidence directory per
  run. They use QMP screendump, losslessly convert PPM to PNG, and retain
  serial output. The measurements come from the guest browser.
* Actions dependencies are time-limited. Preserve the downloaded CDs,
  kernel and inputs for later use. If rebuilding with new artifact IDs,
  update those IDs in the workflows and check the payload hashes.
