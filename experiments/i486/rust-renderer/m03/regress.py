"""Compare complete framebuffer bytes, protocol/header and CSS requests.
Run inside the existing read-only no-network i486 native container.
No host browser/Firefox needed; original C02a outputs are the regression oracle.
"""
import hashlib,json,subprocess,sys,time,threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
root,bins,out=map(lambda x:Path(x).resolve(),sys.argv[1:4])
out.mkdir(parents=True,exist_ok=True)
W,H=800,480
def render(folder,binary,log):
    data=(folder/"index.html").read_bytes()
    if len(data)>262144:raise ValueError("over protocol input limit")
    p=subprocess.Popen(["qemu-i386","-cpu","486",str(binary),str(W),str(H),"0","-1","-1",str(len(data))],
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
def compare(m):
    key=m["id"];folder=root/key
    r=dict(case=key,match=False)
    try:
        dest=out/"regression-logs";dest.mkdir(exist_ok=True)
        for name in ("weststar-cache","weststar-vector"):
            with (dest/(key+"."+name+".log")).open("wb") as log:
                result=render(folder,bins/name,log)
            if name=="weststar-cache":a=result
            else:b=result
        r.update(match=a[:3]==b[:3],baseline_sha256=hashlib.sha256(a[0]).hexdigest(),
                 candidate_sha256=hashlib.sha256(b[0]).hexdigest(),baseline_height=a[1][1],candidate_height=b[1][1],
                 baseline_seconds=a[3],candidate_seconds=b[3],header_match=a[1]==b[1],requests_match=a[2]==b[2])
        if not r["match"]:
            # Store only differences; don't publish raw source files.
            r["changed_pixels"]=sum(a[0][i:i+3]!=b[0][i:i+3] for i in range(0,len(a[0]),3))
    except Exception as e:r["error"]=str(e)
    return r
manifest=json.loads((root/"manifest.json").read_text())
pages=[m for m in manifest if m["status"]=="ready"]
rows=[]
with ThreadPoolExecutor(max_workers=2) as pool:
    for r in pool.map(compare,pages):
        rows.append(r);print(json.dumps(r),flush=True)
        (out/"regression.json").write_text(json.dumps(rows,indent=2))
print(f"M03 REGRESSION {sum(r['match'] for r in rows)}/{len(rows)} pages byte-identical")
# 100 scored cases plus two harness controls, test and reference: 204 pages.
# Real replay pages are also included when present (guest gate requires all four).
sys.exit(not (len(rows)>=204 and all(r["match"] for r in rows)))
