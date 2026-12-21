"""M05 profile, additionally report full live-site table around CSS phases."""
from pathlib import Path
import sys
src,dst=map(Path,sys.argv[1:3])
s=src.read_text()
a='if (!strcmp(name,"release") || !strcmp(name,"output")) {'
assert s.count(a)==1
s=s.replace(a,'if (!strcmp(name,"stylesheet_parse") || !strcmp(name,"cascade") || !strcmp(name,"after_author") || !strcmp(name,"after_css") || !strcmp(name,"release") || !strcmp(name,"output")) {')
a='    if(m03_style_stats)m03_style_stats(name);'
assert s.count(a)==1
s=s.replace(a,a+'\n    m11_stats(name);')
dst.write_text('extern void m11_stats(const char *);\n'+s)
