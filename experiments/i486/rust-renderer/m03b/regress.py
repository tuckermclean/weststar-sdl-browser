"""Compare complete framebuffer bytes, protocol/header and CSS requests.
Run inside the existing read-only no-network i486 native container.
No host browser/Firefox needed; accepted M03 is the regression oracle.
"""
import hashlib,json,subprocess,sys,time,threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
root,bins,out=map(lambda x:Path(x).resolve(),sys.argv[1:4])
out.mkdir(parents=True,exist_ok=True)
W,H=800,480
def render(folder,binary,log,scroll):
    data=(folder/"index.html").read_bytes()
    if len(data)>262144:raise ValueError("over protocol input limit")
    p=subprocess.Popen(["qemu-i386","-cpu","486",str(binary),str(W),str(H),str(scroll),"-1","-1",str(len(data))],
                       stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log,cwd=folder)
    timer=threading.Timer(90 if "--" not in folder.name else 30,p.kill)
    timer.start();requests=[];start=time.monotonic()
    try:
        p.stdin.write(data);p.stdin.flush()
        for _ in range(33):
            line=p.stdout.readline(8192)
            if not line:raise RuntimeError("worker ended before READY")
            if line.startswith(b"CSS "):
                href=bytes.fromhex(line[4:].decode().strip()).decode()
                requests.append(href);path=folder/href
                if href.startswith("sheet-") and "/" not in href and "\\" not in href and path.is_file():
                    b=path.read_bytes();p.stdin.write(str(len(b)).encode()+b"\n"+b)
                else:p.stdin.write(b"-1\n")
                p.stdin.flush();continue
            fields=line.decode().strip().split()
            if len(fields)!=4 or fields[0]!="READY":raise RuntimeError(f"invalid protocol: {line[:100]!r}")
            rgb=p.stdout.read(W*H*3)
            if len(rgb)!=W*H*3 or p.stdout.read(1):raise RuntimeError("invalid framebuffer size")
            if p.wait(timeout=5)!=0:raise RuntimeError("worker nonzero exit")
            return rgb,fields,requests,round(time.monotonic()-start,4)
        raise RuntimeError("too many stylesheets")
    finally:
        timer.cancel()
        if p.poll() is None:p.kill()
        p.wait()
candidates=("weststar-author","weststar-all")
def compare(job):
    m,scroll=job
    key=m["id"];folder=root/key
    r=dict(case=key,scroll=scroll,match=False,candidates={})
    dest=out/"regression-logs";dest.mkdir(exist_ok=True)
    try:
        with (dest/(key+f".{scroll}.weststar-vector.log")).open("wb") as log:
            a=render(folder,bins/"weststar-vector",log,scroll)
        r.update(baseline_sha256=hashlib.sha256(a[0]).hexdigest(),baseline_height=a[1][1],
                 baseline_seconds=a[3])
    except Exception as e:
        r["error"]=str(e);return r
    for name in candidates:
        try:
            with (dest/(key+f".{scroll}."+name+".log")).open("wb") as log:
                b=render(folder,bins/name,log,scroll)
            row=dict(match=a[:3]==b[:3],sha256=hashlib.sha256(b[0]).hexdigest(),
                     height=b[1][1],seconds=b[3],header_match=a[1]==b[1],
                     requests_match=a[2]==b[2])
            if not row["match"]:
                row["changed_pixels"]=sum(a[0][i:i+3]!=b[0][i:i+3] for i in range(0,len(a[0]),3))
            r["candidates"][name]=row
        except Exception as e:
            r["candidates"][name]=dict(match=False,error=str(e))
    r["match"]=all(r["candidates"][v]["match"] for v in candidates)
    return r
manifest=json.loads((root/"manifest.json").read_text())
pages=[m for m in manifest if m["status"]=="ready"]
# Repaint below the fold, including the bottom (worker clamps large offsets).
jobs=[(m,0) for m in pages]
jobs += [(m,scroll) for m in pages if m["id"] in ("wikipedia-486","zen-213","zen-214","zen-218") for scroll in (480,1800,20000)]
rows=[]
with ThreadPoolExecutor(max_workers=2) as pool:
    for r in pool.map(compare,jobs):
        rows.append(r);print(json.dumps(r),flush=True)
        (out/"regression.json").write_text(json.dumps(rows,indent=2))
print(f"M03B REGRESSION {sum(r['match'] for r in rows)}/{len(rows)} viewport comparisons identical in both candidates")
sys.exit(not (len(pages)==212 and len(rows)==224 and all(r["match"] for r in rows)))
