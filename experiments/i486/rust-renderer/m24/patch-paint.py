"""Use the bitmap layout's no-wrap mode for CSS nowrap and pre."""

import sys
from pathlib import Path


path = Path(sys.argv[1])
source = path.read_text()
anchor = """/* Maps word-break and overflow-wrap to a Pango wrap mode; word wrap by default. */
NsPangoWrapMode
ns_paint_wrap_mode_for(const ns_style *style)
{
"""
replacement = """static gboolean ns_style_is_nowrap(const ns_style *style);

/* Resolve white-space before word-break and overflow-wrap. */
NsPangoWrapMode
ns_paint_wrap_mode_for(const ns_style *style)
{
    /* Ellipsis keeps a finite width even when soft wrapping is disabled.
     * Use the same rule for measurement, painting and hit testing. */
    if (ns_style_is_nowrap(style))
        return NS_PANGO_WRAP_NONE;
"""
if source.count(anchor) != 1:
    raise SystemExit("Expected one ns_paint_wrap_mode_for definition")
path.write_text(source.replace(anchor, replacement, 1))
