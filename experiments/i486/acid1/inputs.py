#!/usr/bin/env python3
"""Pinned WPT CSS1 Box Acid Test and its supplied reference."""
import base64,hashlib,json,sys,urllib.request
from pathlib import Path
p=Path(sys.argv[1]);p.mkdir(parents=True,exist_ok=True)
for name,sha in {
    "test.xht":"7aea19a798a8f336b76b26b46775e65a1aab9009",
    "reference.png":"661afb57313e21b456430722cfedaeed115692e1",
}.items():
    req=urllib.request.Request(f"https://api.github.com/repos/web-platform-tests/wpt/git/blobs/{sha}",headers={"User-Agent":"Weststar-Acid1-benchmark","Accept":"application/vnd.github+json"})
    with urllib.request.urlopen(req,timeout=30) as r:
        obj=json.load(r)
    data=base64.b64decode(obj["content"])
    assert hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()==sha
    (p/name).write_bytes(data)
    print(name,sha,len(data),flush=True)
