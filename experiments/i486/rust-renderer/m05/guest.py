"""Only the shared requested offset sequence changes; keep M04b telemetry."""
from pathlib import Path
from plan import SCROLLS
import sys,re
src,dst=sys.argv[1:3]
s=Path(src).read_text()
s,n=re.subn(r'static const int scrolls\[\]=\{[0-9,]+\};',
            'static const int scrolls[]={'+','.join(map(str,SCROLLS))+'};',s)
assert n==1,n
Path(dst).write_text(s)
