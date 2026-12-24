> Historical comparison. Links to external run files omitted. See the [current baseline](../HANDOFF.md).

# Weststar and Dillo from the same CD

The benchmark ISO boots Monolith from CD and keeps its SquashFS mounted on
the disc. Dillo 3.3.0, both Weststar binaries and the four frozen replays
are bundled in that filesystem. The viewport benchmark runs Xvfb
inside the guest and mirrors the shared 800 × 480 X screen onto VGA.
The CD includes the X keyboard compiler, keymaps and Dillo's fonts.

## 86Box 486DX2-66 cold launches

Both browsers used the same ISO, machine settings, 64 MiB of RAM,
local HTTP replay and display stack. The clock starts at the guest's
browser-launch marker. Frames were sampled about every 0.5 emulated seconds.
First content means a frame with readable page text. The last visible
redraw refers to the recorded interval.

| Replay | Browser | First readable content | Last visible redraw |
| --- | --- | ---: | ---: |
| Simple | Weststar M26 | 15.9 s | 22.1 s |
| Simple | Dillo 3.3.0 | 40.6 s | 41.1 s |
| Wikipedia i486 | Weststar M25 | 43.1 s | 53.4 s |
| Wikipedia i486 | Weststar M26 | 39.0 s | 47.3 s |
| Wikipedia i486 | Dillo 3.3.0 | 55.0 s | 72.4 s |

There is one fresh boot per row. Weststar M25 and M26 produced identical
settled Wikipedia screenshots.
Dillo used its full-window mode and Weststar displayed its toolbar.
The browsers used the same screen dimensions and rendered different layouts.

## Monolith framebuffer X server

Both browsers also run from the disc with the native Xfbdev display.
On the Wikipedia replay, tuned Weststar showed its first readable text at
26.7 seconds, and Dillo at 41.2 seconds. Their last visible redraws
were sampled at 32.8 and 55.6 seconds respectively. Each browser ran
once from a fresh boot. The launcher uses the bundled font configuration
for Dillo.

```sh
FONTCONFIG_FILE=/weststar/fonts.conf /weststar/bench dillo wikipedia-486
/weststar/bench weststar wikipedia-486
```

## Host-paced QEMU user-mode navigation

These trials use the CD's 32-bit binaries on a shared 800 × 480 Xvfb
display with QEMU user-mode's 486 instruction model. Browser startup was
outside the warm navigation measurement. Each page was opened by clicking
a link from a local launcher, with three alternating runs per browser.

| Replay | Weststar M26 median first content | Dillo 3.3.0 median first content |
| --- | ---: | ---: |
| Simple | 0.72 s | 0.18 s |
| Wikipedia i486 | 3.01 s | 1.71 s |
| CSS Zen Garden 214 | 4.41 s | 0.28 s |
| Flex/grid | 0.52 s | 0.19 s |

The host-paced cold-launch comparison favored Weststar on all four
replays. Dillo led all four after startup was outside the measurement.

## Weststar presentation change

M26 initializes the white canvas directly, copies opaque document pixels
by rows and uploads only the first painted band and toolbar for its
first X11 present. It passed the stalled-image test and all four frozen
capture comparisons. The isolated host warm test showed lower first
paint medians on Simple, Wikipedia and Flex/grid. CSS Zen Garden was
slower in that sample. The separate speed-optimized Rust build grew by
32 KiB and produced slower medians on the two tested pages, so the
benchmark uses the size-optimized build.
