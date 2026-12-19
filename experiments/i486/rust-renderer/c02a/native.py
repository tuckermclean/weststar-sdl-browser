#!/usr/bin/env python3
"""Run only inside restricted no-network container. Actual i486 binaries."""
import json, os, subprocess, sys, threading, time
from pathlib import Path
from PIL import Image

root=Path(sys.argv[1]).resolve(); binaries=Path(sys.argv[2]).resolve(); out=Path(sys.argv[3]).resolve()
out.mkdir(exist_ok=True,parents=True)
W,H=800,480
def weststar(folder, output, log, binary):
    data=(folder/"index.html").read_bytes()
    p=subprocess.Popen(["qemu-i386","-cpu","486",str(binary),str(W),str(H),"0","-1","-1",str(len(data))],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log,cwd=folder)
    expired=threading.Event()
    def expire():
        expired.set()
        try:p.kill()
        except ProcessLookupError:pass
    timer=threading.Timer(75 if "--" not in folder.name else 12,expire); timer.start()
    stop=threading.Event();rss=[0]
    def monitor():
        while not stop.is_set():
            try:
                for line in Path(f"/proc/{p.pid}/status").read_text().splitlines():
                    if line.startswith("VmHWM:"):rss[0]=max(rss[0],int(line.split()[1]))
            except (OSError,ValueError,IndexError):pass
            stop.wait(.02)
    th=threading.Thread(target=monitor,daemon=True);th.start()
    requested=[]
    try:
        p.stdin.write(data); p.stdin.flush()
        for _ in range(33):
            line=p.stdout.readline(8192)
            if not line: raise RuntimeError("worker ended before READY")
            if line.startswith(b"CSS "):
                href=bytes.fromhex(line[4:].decode().strip()).decode("utf-8")
                requested.append(href)
                # Only the exact local stylesheet names in the snapshot.
                path=folder/href
                if href.startswith("sheet-") and "/" not in href and path.is_file():
                    b=path.read_bytes(); p.stdin.write(str(len(b)).encode()+b"\n"+b)
                else:p.stdin.write(b"-1\n")
                p.stdin.flush()
                continue
            fields=line.decode().strip().split()
            if len(fields)!=4 or fields[0]!="READY":raise RuntimeError("worker protocol: "+repr(line[:100]))
            rgb=p.stdout.read(W*H*3)
            if len(rgb)!=W*H*3:raise RuntimeError("short framebuffer")
            if p.stdout.read(1):raise RuntimeError("trailing bytes")
            if p.wait(timeout=5)!=0:raise RuntimeError("worker nonzero exit")
            Image.frombytes("RGB",(W,H),rgb).save(output)
            return {"document_height":int(fields[1]),"linked_requests":requested,"sampled_qemu_hwm_kib":rss[0]}
        raise RuntimeError("too many CSS requests")
    finally:
        stop.set();th.join(timeout=1);timer.cancel()
        if p.poll() is None:p.kill()
        p.wait()
        if expired.is_set():raise TimeoutError("worker timeout")

rows=[]
for m in json.loads((root/"manifest.json").read_text()):
    if m.get("status")!="ready":continue
    key=m["id"]; folder=root/key
    dest=out/key; dest.mkdir(exist_ok=True)
    engines=("weststar","weststar-fixes","weststar-cache") if m.get("real") or m.get("asset_test") else ("weststar","weststar-fixes")
    for engine in engines:
        row=dict(case=key,engine=engine,status="failed")
        start=time.monotonic()
        output=dest/(engine+".png")
        output.unlink(missing_ok=True)
        try:
            with (dest/f"{engine}.log").open("wb") as log:
                row.update(weststar(folder,output,log,binaries/engine))
            with Image.open(output) as im:
                im=im.convert("RGB")
                row["dimensions"]=list(im.size)
                if im.size!=(W,H):raise RuntimeError("wrong screenshot dimensions")
            if engine.startswith("weststar"):
                lines=(dest/(engine+".log")).read_text(errors="replace").splitlines()
                row["asset_loaded"]=[x.split()[2] for x in lines if x.startswith("R00B_ASSET loaded ")]
                row["asset_missing"]=[x.split()[2] for x in lines if x.startswith("R00B_ASSET missing ")]
                reads=[int(x.split()[2]) for x in lines if x.startswith("C02A_RASTER paint ")]
                row["raster_paint_reads"]=len(reads)
                row["largest_file_surface_bytes"]=max(reads,default=0)
            row["status"]="rendered"
        except Exception as exc:row["error"]=str(exc)
        row["host_elapsed_s"]=round(time.monotonic()-start,3)
        rows.append(row); print(json.dumps(row),flush=True)
        (out/"native-results.json").write_text(json.dumps(rows,indent=2))
(out/"native-results.json").write_text(json.dumps(rows,indent=2))
