# W07d: Acid2 first look

Runs the exact binaries from successful round-two Weststar (both.bin)
and the pinned Stele baseline, under qemu-i386 -cpu 486. No rebuild or
engine modifications. Both render at 800x480. Independent short workflow
on experiment/acid2, leaving experiment/i486-musl and upstream CI alone.

The WPT Acid2 test and its official reference asset are retrieved by
immutable Git blob hash. See https://github.com/web-platform-tests/wpt/tree/master/acid/acid2
and https://www.webstandards.org/action/acid2/guide/.

Four separately labeled cases:
- test.html: untouched test source; initial viewport only, not #top.
- anchored-inline.html: approximate anchor position by hiding introduction
  and removing 100em top margin; inline the preferred data stylesheet.
- css-only.html: same approximation, with resource URLs removed and image
  backgrounds replaced by none. Missing imagery is NOT repaired.
- css-shapes.html: further remove unsupported object/img tags if needed.

Only the original is the unmodified test, and the headless driver lacks
fragment scrolling, PNG/data URLs, and HTTP error handling needed for a
formal pass. None of these captures will be called a conformance pass.
The diagnostic exact face-pixel count is descriptive only. No synthetic
browser image is substituted for an abort. All logs, fixtures, individual
actual PNGs and a comparison contact sheet are uploaded. The workflow's
success means the capture completed, not that Acid2 passed.
