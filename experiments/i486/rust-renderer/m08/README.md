# M08 — compact inline layout storage

M07 established two clean 14 MiB boots of the M06 binary, but both 12 MiB
boots timed out before Wikipedia's first frame. The blank page worked.
The M06 Wikipedia census found 6,869 inline attributes (112 bytes each on
i486) and 1,142,784 allocated bytes in box-array data at layout release.

## Hypothesis

Store the common record as a tagged union (32 bytes on i486), retaining
the original size_t ranges, double precision, borrowed DOM/style pointers,
and special cases that simultaneously need multiple values. The seven
form-control kinds own a separate full-precision payload. Clone it at each
append/crop/copy and destroy it with the owning array entry; no ordinary
record incurs a sidecar. Use 1.5x element-count growth for these arrays only,
rather than power-of-two byte capacity. Do not evict content, change layout
geometry, remove features, or touch the upstream sources.

The 6,869 records alone imply about 537 KiB less logical storage before
capacity and rare-payload costs; actual RSS is a separate question.

## Acceptance / experiment

- Rebuild and checksum the unchanged M06 control and guest PID1 against
  M07, plus independent M08 plain/profile binaries; pinned Linux 6.12,
  no swap, emulated i486.
- Check the exact layout record size and actual ownership helpers with an
  i486 probe; preserve prior probes.
- Four 128 MiB boots, nine cases each, nine scroll requests per session.
  Require CRC, geometry, CSS-request parity, consistent structural counts,
  profiler reconciliation, and census reconciliation. Charge the separate
  control allocations to box array data.
- Bytewise persistent replay of 229 sessions / 981 frames on the same
  assets, including mixed inline styles, text slicing and form controls.
- Require Wikipedia savings of at least 512 KiB in each of: box-array
  allocations at release (including sidecars), total tracked heap at
  release and final idle, and plain anonymous RSS at final idle.
- Two cold 14 MiB M08 sessions must complete Wikipedia and blank with
  matching frames and no >256 KiB warm revisit growth. Repeat at 12 MiB
  twice for M06 and twice for M08. A recorded Wikipedia timeout/OOM with
  matching partial frames, valid boot and completed blank is a legitimate
  experimental outcome at 12 MiB, not acceptance failure. Unexpected
  errors, missing evidence, or rendering differences are failures.

The experiment is deliberately narrow; it does not imply full document
web compatibility or actual 486 performance. No Rust rewrite yet.
