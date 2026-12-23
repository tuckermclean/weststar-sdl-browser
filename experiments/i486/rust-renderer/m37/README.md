# Viewport interaction and wide Zen Garden layout

The reading build exposes the viewport's CSS scroll and scrollbar policy to
the X11 shell. An axis with `overflow: hidden` or `clip` accepts fragment
jumps and hides its rail. Ordinary viewport scrolling is disabled on that
axis. When the root's overflow is visible on both axes, body overflow
supplies the viewport policy. Root `scrollbar-width: none` hides the rails
and allows scrolling. Independently scrollable descendants keep their own
policy and offsets.

Hover uses the committed canvas position and the existing DOM hit test.
The input thread coalesces pointer motion without cancelling the current
paint. Leaving the canvas clears the target. Interactive pages with hover
rules keep the author sheets for recascade. The engine checks type, ID and
class requirements on the ancestors whose hover state changed, then
recascades and reflows when those rules may apply. Restyling preserves
scroll offsets in nested boxes. Geometry-changing hover styles use the
same path as color changes. Pages without hover rules release the author
sheets after layout as before, unless they are needed for a pending image
relayout.

Design 214 switches to floated columns at the wide breakpoint. The
browser previously applied normal block auto margins to the floats, which
shifted the article into the sidebar. Float auto margins resolve to zero,
including for floated tables. The blank generated inline in the subtitle
also retains its horizontal padding without increasing the line height.

`test-interaction.py` covers the real Acid2 pointer entry and exit,
viewport overflow on both axes, hidden rails with working scrolling,
nested scroll position across a hover restyle, and the responsive layout.
Use an Xvfb screen of 1600×900 with the i486 QEMU runner, Pillow and xdotool.
The original Zen Garden design was also replayed at 800×600 and 1600×900
at 100 percent, and at 800×600 at 50 percent. The test inputs keep their
existing stylesheet and image bytes.

For integration, bring the viewport policy and hover entry point into the
browser engine, keep the input coalescing at the platform boundary, and
apply the float and generated-inline changes in layout. The current hover
path uses a full recascade and layout for eligible changes.

The browser controls, font-led zoom, SVG, RGB565 scrolling, and offline
history tests pass with the same executable. The 86Box boot used the
64 MiB Shuttle HOT-433A 486DX2-66 at 800×600 RGB565. The benchmark CD
executable is `/interaction/weststar`. Its offline Acid2 page is
`file:///conformance/acid2.html` and the original Zen Garden design is
`file:///conformance/zen-214.html`.
