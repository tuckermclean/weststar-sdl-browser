"""Exact one-shot vs persistent replay, with full-height reference as a separate report."""
import hashlib,json,subprocess,sys,time,threading,struct,zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from plan import GUEST_CASES,LONG_CASES,SCROLLS,SHORT_SCROLLS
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
    timer=threading.Timer(240 if binary.name=="weststar-session" else 90,p.kill);timer.start()
    return p,timer,data
def stop(p,timer):
    timer.cancel()
    if p.poll() is None:p.kill()
    p.wait()
    p.stdin.close();p.stdout.close()
def once(folder,binary,scroll,log):
    t=time.monotonic()
    p,timer,data=start(folder,binary,scroll,log)
    try:
        p.stdin.write(data);p.stdin.flush()
        a=frame(p,folder,scroll,True)
        if p.stdout.read(1) or p.wait(timeout=5)!=0:raise RuntimeError("invalid one-shot exit")
        return (*a,round(time.monotonic()-t,4))
    finally:stop(p,timer)
def crc(rgb):return f"{zlib.crc32(rgb)&0xffffffff:08x}"
def compare_pixels(a,b):
    if a==b:return 0,0
    n=0;maxdelta=0
    for i in range(0,len(a),3):
        if a[i:i+3]!=b[i:i+3]:
            n+=1;maxdelta=max(maxdelta,*(abs(a[i+j]-b[i+j]) for j in range(3)))
    return n,maxdelta
def case(job):
    suite,key,scrolls=job
    folder=(guest if suite=="guest" else corpus)/key
    tag=suite+"."+key
    row=dict(suite=suite,case=key,requested=list(scrolls),frames=[],match=False)
    refs={}
    try:
        # The first one-shot determines clamp geometry. Still test each unique
        # requested offset, except if both one-shot types already rendered the
        # identical clamped offset. The session header must independently clamp.
        for req in dict.fromkeys(scrolls):
            if 0 in refs:
                a0,b0=refs[0]
                if a0[1][1]==b0[1][1]:
                    actual=min(req,int(a0[1][1])-H)
                    other=next((k for k,(a,b) in refs.items() if int(a[1][2])==int(b[1][2])==actual),None)
                    if other is not None:
                        refs[req]=refs[other];continue
            with (logs/f"{tag}.{req}.full.log").open("wb") as f:a=once(folder,bins/"weststar-all",req,f)
            with (logs/f"{tag}.{req}.band.log").open("wb") as f:b=once(folder,bins/"weststar-band128",req,f)
            refs[req]=(a,b)
        with (logs/f"{tag}.session.log").open("wb") as log:
            t=time.monotonic();p,timer,data=start(folder,bins/"weststar-session",scrolls[0],log)
            try:
                p.stdin.write(data);p.stdin.flush()
                all_css=None
                for i,req in enumerate(scrolls):
                    if i:
                        t=time.monotonic();p.stdin.write(f"SCROLL {req}\n".encode());p.stdin.flush()
                    rgb,head,css=frame(p,folder,req,i==0)
                    if i==0:all_css=css
                    idle=p.stdout.readline(128)
                    if idle!=f"IDLE {i} {head[2]}\n".encode():raise RuntimeError(f"invalid IDLE {idle!r}")
                    ms=round((time.monotonic()-t)*1000,2)
                    a,b=refs[req]
                    d,md=compare_pixels(b[0],rgb)
                    f,fd=compare_pixels(a[0],rgb)
                    same=(d==0 and head==b[1] and all_css==b[2])
                    full_same=(f==0 and head==a[1] and all_css==a[2])
                    rr=dict(frame=i,requested=req,scroll=int(head[2]),doc_height=int(head[1]),bytes=len(rgb),
                            crc32=crc(rgb),band_crc32=crc(b[0]),full_crc32=crc(a[0]),sha256=hashlib.sha256(rgb).hexdigest(),
                            match=same,full_match=full_same,changed_pixels=d,max_delta=md,
                            full_changed_pixels=f,full_max_delta=fd,css=len(all_css),seconds=ms/1000,
                            cold_band_seconds=b[3],cold_full_seconds=a[3])
                    row["frames"].append(rr)
                    if suite=="guest" and key=="wikipedia-486":
                        png(screens/f"wikipedia.{i:02d}.scroll-{head[2]}.png",rgb)
                p.stdin.write(b"QUIT\n");p.stdin.flush()
                if p.stdout.read(1) or p.wait(timeout=10)!=0:raise RuntimeError("invalid persistent exit")
            finally:stop(p,timer)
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
print(f"M04 REPLAY {sum(r['match'] for r in rows)}/{len(rows)} sessions exact vs one-shot band128; "
      f"{sum(f['match'] for r in rows for f in r['frames'])}/{sum(len(r['frames']) for r in rows)} frames exact")
# Existing full-vs-strip rounding differences remain separately visible.
sys.exit(not (len(rows)==len(jobs) and all(r["match"] for r in rows)))
