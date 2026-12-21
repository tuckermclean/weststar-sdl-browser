"""Keep all original modes; add longer scroll trace for boundary and deep-page parity."""
from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
a='mode=="--m13-replay" || mode=="--m14-scroll"'
b=a+' || mode=="--m15-scroll"'
assert s.count(a)==1;s=s.replace(a,b)
a='let offsets:&[u32]=if mode=="--m14-scroll" {&[0,32,64,96,64,32,0,512,544,0,0]}else{&[0,480,0]};'
b='let offsets:&[u32]=if mode=="--m15-scroll" {&[0,1,31,127,128,129,96,32,0,512,544,545,1024,1056,1088,1024,2048,2080,2112,2048,0,0]}else if mode=="--m14-scroll" {&[0,32,64,96,64,32,0,512,544,0,0]}else{&[0,480,0]};'
assert s.count(a)==1;p.write_text(s.replace(a,b))
