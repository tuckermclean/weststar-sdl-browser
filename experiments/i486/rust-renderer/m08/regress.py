"""Same-run M06 vs M08 persistent replay: exact bytes, geometry and CSS requests."""
import hashlib,json,subprocess,sys,time,threading,struct,zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
GUEST_CASES=("blank","wikipedia-486","zen-213","zen-214","zen-218","cache-pressure--test","cache-reuse--test","styles-repeated","styles-edge","band-position","band-effects","band-overlap","value-payloads","inline-payloads")
LONG_CASES=("wikipedia-486","zen-213","zen-214","zen-218","band-position","band-effects","band-overlap")
SCROLLS=(0,64,128,480,960,1800,3600,6000,9000,20000,1800,480,0,480,0,480,0)
SHORT_SCROLLS=(0,480,0)
W,H=800,480
guest,corpus,bins,out=map(lambda x:Path(x).resolve(),sys.argv[1:5])
out.mkdir(parents=True,exist_ok=True)
logs=out/"replay-logs";logs.mkdir(exist_ok=True)
screens=out/"screenshots";screens.mkdir(exist_ok=True)
def png(path,rgb):
    def chunk(kind,data):
        return struct.pack(">I",len(data))+kind+data+struct.pack(">I",zlib.crc32(kind+data)&0xffffffff)
    scan=b"".join(b"\0"+rgb[y*W*3:(y+1)*W*3] for y in range(H))
    path.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",W,H,8,2,0,0,0))
                     +chunk(b"IDAT",zlib.compress(scan))+chunk(b"IEND",b""))
def frame(p,folder,requested,allow_css):
    requests=[]
    for _ in range(33):
        line=p.stdout.readline(8192)
        if not line:raise RuntimeError("worker ended before READY")
        if line.startswith(b"CSS "):
            if not allow_css or len(requests)>=32:raise RuntimeError("unexpected CSS request during scroll")
            href=bytes.fromhex(line[4:].decode().strip()).decode();requests.append(href);path=folder/href
            if href.startswith("sheet-") and "/" not in href and "\\" not in href and path.is_file():
                data=path.read_bytes();p.stdin.write(str(len(data)).encode()+b"\n"+data)
            else:p.stdin.write(b"-1\n")
            p.stdin.flush();continue
        fields=line.decode().strip().split()
        if len(fields)!=4 or fields[0]!="READY" or fields[3]!="-":raise RuntimeError(f"invalid READY {line[:100]!r}")
        dh,scroll=map(int,fields[1:3])
        if not H<=dh<=20000 or scroll!=min(requested,dh-H):raise RuntimeError(f"invalid geometry {fields}")
        rgb=p.stdout.read(W*H*3)
        if len(rgb)!=W*H*3:raise RuntimeError(f"truncated framebuffer {len(rgb)}")
        return rgb,fields,requests
    raise RuntimeError("too many CSS requests")
def start(folder,binary,scroll,log):
    data=(folder/"index.html").read_bytes()
    if len(data)>262144:raise ValueError("HTML exceeds worker limit")
    p=subprocess.Popen(["qemu-i386","-cpu","486",str(binary),str(W),str(H),str(scroll),"-1","-1",str(len(data))],
                       stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log,cwd=folder)
    timer=threading.Timer(240,p.kill);timer.start()
    return p,timer,data
def stop(p,timer):
    timer.cancel()
    if p.poll() is None:p.kill()
    p.wait()
    p.stdin.close();p.stdout.close()

def case(job):
    suite,key,scrolls=job
    folder=(guest if suite=="guest" else corpus)/key
    row=dict(suite=suite,case=key,requested=list(scrolls),frames=[],match=False)
    processes=[]
    try:
        with (logs/f"{suite}.{key}.control.log").open("wb") as loga,(logs/f"{suite}.{key}.compact.log").open("wb") as logb:
            try:
                for name,log in (("weststar-compact",loga),("weststar-layout",logb)):
                    p,timer,data=start(folder,bins/name,scrolls[0],log)
                    processes.append((p,timer));p.stdin.write(data);p.stdin.flush()
                for i,req in enumerate(scrolls):
                    vals=[]
                    for p,_ in processes:
                        if i:
                            p.stdin.write(f"SCROLL {req}\n".encode());p.stdin.flush()
                        rgb,head,css=frame(p,folder,req,i==0)
                        idle=p.stdout.readline(128)
                        if idle!=f"IDLE {i} {head[2]}\n".encode():raise RuntimeError(f"invalid IDLE {idle!r}")
                        vals.append((rgb,head,css))
                    a,b=vals
                    same=a==b
                    row["frames"].append(dict(frame=i,requested=req,scroll=int(b[1][2]),doc_height=int(b[1][1]),bytes=len(b[0]),
                        crc32=f"{zlib.crc32(b[0])&0xffffffff:08x}",control_crc32=f"{zlib.crc32(a[0])&0xffffffff:08x}",match=same))
                    if not same or (suite=="guest" and key=="wikipedia-486" and i in (0,6,9)):
                        png(screens/f"{suite}.{key}.{i}.control.png",a[0])
                        png(screens/f"{suite}.{key}.{i}.compact.png",b[0])
                for p,_ in processes:
                    p.stdin.write(b"QUIT\n");p.stdin.flush()
                    if p.stdout.read(1) or p.wait(timeout=10)!=0:raise RuntimeError("invalid persistent exit")
            finally:
                for p,timer in processes: stop(p,timer)
        row["match"]=len(row["frames"])==len(scrolls) and all(f["match"] for f in row["frames"])
    except Exception as e:row["error"]=str(e)
    return row
gmanifest=json.loads((out/"manifest.json").read_text())
manifest=json.loads((corpus/"manifest.json").read_text())
# Exact guest replay assets (not an independently generated snapshot).
gkeys=[x["id"] for x in gmanifest if x["status"]=="ready"]
keys=[x["id"] for x in manifest if x["status"]=="ready"]
assert set(gkeys)==set(GUEST_CASES) and len(keys)==215
jobs=[("guest",k,SCROLLS) for k in gkeys]+[("regression",k,SCROLLS if k in LONG_CASES else SHORT_SCROLLS) for k in keys]
# The long cases are also tested against the independent regression corpus.
rows=[]
with ThreadPoolExecutor(max_workers=2) as pool:
    for r in pool.map(case,jobs):
        rows.append(r)
        print(json.dumps(dict(suite=r["suite"],case=r["case"],match=r["match"],frames=len(r["frames"]),
                              mismatches=[f["frame"] for f in r["frames"] if not f["match"]],error=r.get("error"))),flush=True)
        (out/"replay.json").write_text(json.dumps(rows,indent=2))
print(f"M08 REPLAY {sum(r['match'] for r in rows)}/{len(rows)} sessions exact vs M06 control; "
      f"{sum(f['match'] for r in rows for f in r['frames'])}/{sum(len(r['frames']) for r in rows)} frames exact")
sys.exit(not (len(rows)==len(jobs) and all(r["match"] for r in rows)))
