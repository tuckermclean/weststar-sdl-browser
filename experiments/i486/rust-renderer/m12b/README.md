# M12B — reuse the successful Dillo cross-build

M12 run 50819844134 passed the entire native benchmark and cross-compiled
Dillo 3.3.0 for the minimum CPU i486. Its CPU-486 user-mode smoke ran and
reported the real image/SSL capabilities. Target measurements (bytes):

* Dillo: 899,348
* Dillo and associated ELF tools: 1,232,248
* Deduplicated DT_NEEDED closure: 12,739,688
* Buildroot target filesystem: 38,071,266 (separate from linked closure)

The guest failed with ENOEXEC (-8) while launching /m12-init; the archived
kernel.config confirms CONFIG_BINFMT_SCRIPT was disabled. The kernel mounted the disk successfully. Rebuild precisely that Linux
config with the script handler enabled; reuse the pinned disk and original
replay. Inspection of the archived disk also confirmed that there is no
BusyBox timeout applet. Replace only the guest init on a copy of that disk,
remove its timeout calls, check the exact patched script by readback, and
bound the whole boot with the host watchdog. No C++ toolchain, browser, or X-server rebuild is needed.

M12B verifies 64 MiB boot/rendering first. If successful, it tries 16 MiB:
then 32/24 MiB if 16 fails, or 12/8 MiB if 16 succeeds. Only a complete
64 MiB render set is a gate; additional memory tiers are measured outcomes,
not mandatory passes. Require 800x480 decoded screenshots distinct from
blank and retain guest diagnostic logs. A completed screen must still be
reviewed for rendering fidelity and errors. QEMU host-paced timing does not
count toward the 86Box speed competition.

The original complete build remains M12. M12B deliberately downloads the
same-run artifact while it is available rather than rebuild 35 minutes of
toolchain and GUI stack. An expired artifact requires a fresh M12 build.
