# M01 — actual guest memory (no Rust rewrite)

C02a's host QEMU RSS is not target memory. This measurement uses the **unchanged**
C02a static i486-musl executables running in a full-system QEMU 486 guest, under
a minimal Linux 6.12 x86-32 kernel configured for M486. The boot and file cache use
actual guest RAM. The corpus and binaries reside on a read-only ext2 virtual disk,
not in an initramfs. No networking, X server, swap, or scripting is enabled.
The guest controller is a separate tiny static C process / PID 1; no instrumentation
is linked into the renderers. The kernel archive checksum, config and binary hashes
are retained. The guest monitor was locally smoke-tested with a fake worker and a
4 MiB touched allocation, not locally run on an actual 486 VM.

## Measurements
- Guest kernel `wait4()` ru_maxrss (KiB): peak RSS per renderer, not host QEMU RSS.
  Kernel resident counters can be batched; the guest monitor also reports exact
  `/proc/PID/smaps_rollup` RSS at paint completion and `VmHWM`.
  Use the maximum of the kernel peak counter and the exact checkpoint as a measured
  lower bound on true peak resident RAM. It is not total heap requested.
- Anonymous and non-anonymous resident pages at paint completion; anonymous includes
  heap and stack, non-anonymous includes executable/file mapping pages. This is not
  a per-subsystem heap breakdown. PSS and private-dirty are also logged.
- Guest MemAvailable before render, at paint completion and after worker exit;
  guest MemTotal and SwapTotal at each boot.
- Compare blank page, Wikipedia i486, pinned Zen Garden 213/214/218, and exact
  cache pressure/reuse controls, always 800x480. All three C02a binaries run at
  64 MiB; only the cache candidate runs at 32, 16, and 8 MiB.
- Every completed render must match the exact RGB888 CRC32 from the separately
  executed same binary/input pair in qemu-i386 user-mode. The user-mode host PNG
  outputs are preserved. A 4 MiB fully touched anonymous mmap calibration validates
  that guest kernel accounting reflects real allocations.

## Interpretation
An 8/16 MiB boot or rendering failure is **data**, not a harness failure. A
successful roomy 64 MiB run requires all seven inputs (including Wikipedia),
all 21 framebuffer matches, nonzero guest RSS, zero swap, and a valid calibration.
Smaller RAM limits are diagnostic. Unsuccessful renders, failure-to-boot, timeouts
and serial logs remain in the artifact. We do not infer physical 486 performance
from TCG latency. Measurements only cover the renderer and this minimal guest,
not Stele's UI, TLS, X, native compressed image decoding or the full Monolith ISO.
The replay still uses host-predecoded assets, not downloaded images decoded on target.
