"""Replace the inset box-shadow stroke with padding-box shadow coverage."""
from pathlib import Path
import sys


if sys.argv[1] == "--pattern":
    pattern = Path(sys.argv[2])
    source = pattern.read_text()
    marker = "static void\nfetch_surface("
    assert source.count(marker) == 1
    source = source.replace(marker, Path(__file__).with_name("bilinear-mask.inc").read_text() + "\n" + marker)
    marker = "    /* Texels per pixel along each pixel axis:"
    assert source.count(marker) == 1
    source = source.replace(marker, """    if (pat->filter == GFX_FILTER_BILINEAR &&
        fetch_bilinear_a8_axis(s, m, x, y, len, out))
        return;
""" + marker)
    pattern.write_text(source)
    sys.exit(0)


painter = Path(sys.argv[1])
source = painter.read_text()
marker = "/* Paints a block's decorations: shadows, background layers, mask, borders and outline. */"
assert source.count(marker) == 1
source = source.replace(marker, Path(__file__).with_name("inset-shadow.inc").read_text() + "\n" + marker)
old = """            if (!sh->inset) continue;
            gfx_save(cr);
            rounded_rect_path(cr, border_x, border_y, border_w, border_h, radii);
            gfx_clip(cr);
            gfx_set_source_rgba(cr,
                sh->r / 255.0, sh->g / 255.0, sh->b / 255.0, sh->a / 255.0);
            gfx_set_line_width(cr, sh->blur > 0 ? sh->blur : 4);
            gfx_translate(cr, sh->x, sh->y);
            rounded_rect_path(cr, border_x, border_y, border_w, border_h, radii);
            gfx_stroke(cr);
            gfx_restore(cr);"""
new = """            if (sh->inset)
                paint_inset_box_shadow(cr, b, sh, border_x, border_y, border_w, border_h, radii);"""
assert source.count(old) == 1
painter.write_text(source.replace(old, new))
