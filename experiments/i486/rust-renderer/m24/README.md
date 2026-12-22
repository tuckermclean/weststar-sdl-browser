# M24 bitmap text wrapping

M23 recorded a 36,305 px GitHub homepage footer grid alongside the 997 px
Chromium reference. Its geometry trace localizes the height to narrow and
zero-width grid cells. Their text uses `white-space: nowrap` and
`text-overflow: ellipsis`. M23 kept a finite layout width for ellipsis, but
its bitmap implementation ignored the ellipsis mode and still soft-wrapped.

Use `NS_PANGO_WRAP_NONE` for `nowrap` and `pre` before considering
`word-break` or `overflow-wrap`. Measurement, painting and hit testing call
the same wrap-mode resolver. Explicit line breaks in preformatted text still
work. The bitmap renderer clips overflow and still needs an ellipsis glyph
implementation.

The regression fixture checks the grid and its following marker, narrow
unwrapped text, explicit breaks and an ordinary wrapping control. It runs
against the frozen M23 executable and the candidate. The unchanged offline
corpus is checked for pixel parity, and the live workflow publishes geometry
and screenshots for GitHub and Google News.

In the local i486 run the fixture grid measured 140 px, matching Chromium.
The frozen M23 control measured 912 px. All four frozen viewports matched
pixel for pixel. The live GitHub footer measured 999 px, compared with
36,305 px in M23 and 997 px in the JS-disabled Chromium reference. These
public-page measurements use separate live captures.
