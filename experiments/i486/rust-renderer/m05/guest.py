"""M05 scroll plan; avoid unrelated serial writes during worker start."""
from pathlib import Path
from plan import SCROLLS
import sys,re
src,dst=sys.argv[1:3]
s=Path(src).read_text()
s,n=re.subn(r'static const int scrolls\[\]=\{[0-9,]+\};',
            'static const int scrolls[]={'+','.join(map(str,SCROLLS))+'};',s)
assert n==1,n
# The worker can reach its first checkpoint before the parent runs again.
# A parent printf on the same serial device can split a worker record.
# Frame, VM idle, and result records already carry the PID. All remaining
# controller output occurs before fork, after IDLE, or after wait4.
early='    printf("M04_PID pid=%d\\n",p);\n'
assert s.count(early)==1
s=s.replace(early,"")
Path(dst).write_text(s)
