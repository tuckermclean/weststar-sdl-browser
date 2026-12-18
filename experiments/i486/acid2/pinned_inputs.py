#!/usr/bin/env python3
"""Materialize pinned original WPT files, verify Git blob identity."""
from pathlib import Path
import base64,hashlib,json,sys
assets=json.loads((Path(__file__).parent/"wpt-assets.json").read_text())
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
for name,item in assets.items():
    data=base64.b64decode(item["base64"])
    actual=hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()
    assert actual==item["sha"],(name,actual,item["sha"])
    dst=out/name;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(data)
    print(name,actual,len(data),flush=True)
