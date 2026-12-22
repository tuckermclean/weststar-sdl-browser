from pathlib import Path
import sys
src,dst=map(Path,sys.argv[1:]);s=src.read_text()
for old,new in (('ns_svg_intrinsic_size','m21_placeholder_intrinsic'),('ns_svg_render_node','m21_placeholder_render'),('ns_svg_hit_node','m21_placeholder_hit')):
 assert s.count(old)==1
 s=s.replace(old,new)
a='!g_ascii_strcasecmp(mime,"image/gif"))'
assert s.count(a)==1
s=s.replace(a,'!g_ascii_strcasecmp(mime,"image/gif")||(!getenv("M21_NO_SVG")&&!g_ascii_strcasecmp(mime,"image/svg+xml")))')
dst.write_text(s)
