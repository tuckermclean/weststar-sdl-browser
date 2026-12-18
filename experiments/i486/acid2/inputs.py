#!/usr/bin/env python3
"""Pin the upstream test and reference by Git blob, not a moving branch."""
import base64,hashlib,json,sys,urllib.request
from pathlib import Path
p=Path(sys.argv[1]);p.mkdir(parents=True,exist_ok=True)
for name,sha in {
    "test.html":"0407bac5dc45a406f4e38612521f671e8d136d47",
    "reference.html":"66eed5ae3553c879af28cf8d4b479dac7adfd0f3",
    "reference.png":"7aee7609d6ade6e39ad53b04a9f61e55f3b00c76",
    "404.html":"a17f4ecb85ab33ffce52d20e9cc8b1c7c109b0af",
}.items():
    url=f"https://api.github.com/repos/web-platform-tests/wpt/git/blobs/{sha}"
    req=urllib.request.Request(url,headers={"User-Agent":"Weststar-Acid2-benchmark","Accept":"application/vnd.github+json"})
    with urllib.request.urlopen(req,timeout=30) as r:
        obj=json.load(r)
    data=base64.b64decode(obj["content"])
    assert hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()==sha
    (p/name).write_bytes(data)
    print(name,sha,len(data),flush=True)
