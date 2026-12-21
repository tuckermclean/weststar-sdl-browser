# M07: physical RAM floor

M06 passed at 16 MiB (CI run 50694224441, commit
`1bcbf5fa9cdfb1f224ba650a6bf986aab2cca634`). Do not optimize the renderer until
we have measured its actual floor.

Use M06's pinned build chain, compact renderer, uninstrumented persistent
session protocol, same Linux 6.12 i486 kernel, no swap, same 800×480 viewport
and nine scroll positions. Rebuild M06 and record the SHA-256 of its executable,
PID 1 and kernel; the executable, PID 1, kernel configuration and source hashes must equal the M06 artifact hashes.
Capture one bounded Wikipedia replay, hash every input, and reuse it across
all trials. Unlike a browser with networking, these are offline frozen page
replays. The snapshot is reacquired once, not assumed identical to the old
HTTP capture; parity is against the same-run 128 MiB reference.

Boot a fresh QEMU pc/486 guest and read-only ext2 disk for each trial.
128 MiB reference; two independent boots each at 16, 14, 12, 10 and 8 MiB.
Run Wikipedia first (cold session) and blank second (lightweight follow-up).
Record raw serial logs and host outcomes even on failure. Continue lower
RAM trials even if an earlier one fails.

Report physical RAM vs Linux MemTotal, approximate reserved memory, boot and
pre-session availability, minimum *sampled idle* available RAM, per-frame
render/transfer time, process peak RSS, anonymous idle memory, major page
faults, and any explicitly available global VM counters. Existing kernel
configuration disables VM_EVENT_COUNTERS, so those counters are unavailable,
not zero; process faults and MemAvailable are pressure proxies, not direct
reclaim totals. Never infer actual hardware speed from TCG.

A valid experiment requires a calibrated 128 MiB reference, both 16 MiB
control trials to pass, identical M06 binary/controller hashes and a recorded
outcome for every trial. A lower-RAM trial passes only with valid i486/no-swap
boot and complete nine-frame CRC parity for Wikipedia and blank, clean process
exit and controller shutdown. Kernel panic, guest timeout and OOM are recorded
results, not automatically failed CI. Harness errors or a broken control
invalidate the result. Report the minimum tested RAM with both trials
passing; no extrapolation below it, and no blanket whole-web guarantee.
