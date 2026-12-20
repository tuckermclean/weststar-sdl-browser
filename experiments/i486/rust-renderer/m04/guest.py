"""Reuse M01's guest init, calibration, CSS loader, CRC, watchdog and shutdown."""
from pathlib import Path
from plan import SCROLLS
import sys
src,dest=sys.argv[1:3]
s=Path(src).read_text()
assert s.count("#include <unistd.h>")==1
s=s.replace("#include <unistd.h>","#include <unistd.h>\n#include <time.h>")
a=s.index("static void run(");b=s.index("int main(int argc",a)
run=Path(__file__).with_name("guest-run.c").read_text()
seq="static const int scrolls[]={"+",".join(map(str,SCROLLS))+"};\n"
Path(dest).write_text(s[:a]+seq+run+"\n"+s[b:])
