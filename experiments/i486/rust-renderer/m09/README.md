# M09 — sparse CSS property vectors

M08 finished two 12 MiB boots of Wikipedia, while M06 timed out. M08
still retains 451 distinct dense CSS property vectors on the specimen:
273 pointers per vector, 7,542 non-null slots, 482.7 KiB requested.
That is roughly 94% empty. M08 is the exact unchanged control.

## Representation

Dense slots during cascade; freeze each finalized private vector before
sharing or publishing it. The allocation has a common refcount header,
35 presence-mask bytes and 35 prefix-rank bytes (rounded to pointer
alignment), and just the non-null value pointers. Byte rank uses bounded
integer operations, no POPCNT, no hashing or linear scan. Dense fallback
preserves highly populated vectors, including counts above 255.
No changes to CSS properties, CSS value representation, document geometry,
or off-screen retention. The 273-prop count is from the M08 probe.

Reference ownership moves without extra refs on freeze. Shared mutation
materializes private dense storage and balances value refs; animation
writers detach before freeing/replacing old values. Existing pseudo-style
sharing and shell lifetimes are retained. The probe tests real ownership,
rank, empty/near-full vectors and same-process dense versus sparse lookups.

## Gates

- Rebuild the M08 plain control and verify its known digest and exact
  PID1 digest. Static i486 binaries; unchanged kernel and matched assets
  within the run. Four independent 128 MiB boots, nine cases, nine frames.
- 229 offline replay sessions, 981 byte-identical frames. Existing M06
  and M08 probes plus the new ownership/rank probe.
- Wikipedia: >=350 KiB less complete style-vector allocation, >=320 KiB
  net tracked release/final heap savings, >=256 KiB plain final anonymous
  RSS savings. Structural counts and census/profile accounting must agree.
- Two cold 12 MiB M09 boots must complete; two 10 MiB control and two
  10 MiB candidate boots are exploratory. Explicit timeout or OOM with
  matching partial frames, valid boot and complete blank is acceptable
  at 10 MiB only. Other errors/missing results fail the gate.
- Report first frame, full sequence CPU/wall time, cold RAM pressure and
  major faults, and 2,097,152 mixed property lookups in the same qemu-user
  process. No claim of cycle-accurate physical i486 performance.
- Report anonymous RSS minus tracked heap as a diagnostic residual, not
  as evidence that all untracked memory is allocator fragmentation.

This is a retained-document experiment. 10 MiB operation is not promised
by the expected savings; the kernel and guest overhead remain unchanged.
