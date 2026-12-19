#!/usr/bin/env python3
"""Generate fresh self-contained C01 pairs and independent pixel oracles."""
import argparse, hashlib, json, re, subprocess
from html.parser import HTMLParser
from pathlib import Path
from PIL import Image, ImageDraw
from cases import CASES, W, H

HERE=Path(__file__).resolve().parent
WPT=json.loads((HERE/"wpt.json").read_text())
def digest(b):return hashlib.sha256(b).hexdigest()

class Guard(HTMLParser):
    def __init__(self,files):
        super().__init__(convert_charrefs=True);self.files=files;self.matches=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs); tag=tag.lower()
        if tag in ("script","iframe","frame","object","embed","base","video","audio","img","source","svg"):
            raise ValueError(f"unsupported active/resource element {tag}")
        if any(k.startswith("on") for k in a) or "src" in a or "srcset" in a:
            raise ValueError("active/resource HTML attribute")
        if "reftest-wait" in (a.get("class") or "").split():raise ValueError("script-delayed reftest")
        if tag=="meta" and (a.get("http-equiv") or "").lower()=="refresh":raise ValueError("meta refresh")
        if tag=="link":
            rel=(a.get("rel") or "").lower().split()
            if "match" in rel:self.matches.append(a.get("href"))
            elif "stylesheet" in rel:
                if a.get("href") not in self.files:raise ValueError("external stylesheet")
            elif not set(rel).issubset({"author","help","license","alternate"}):raise ValueError("unexpected link relation")
    handle_startendtag=handle_starttag

def guarded(raw,files):
    s=raw.decode("utf-8")
    if re.search(r"(?i)@import\b|url\s*\(",s):raise ValueError("resource-bearing CSS not supported")
    p=Guard(files);p.feed(s);p.close();return p.matches

def wpt_cases(root,verify):
    if verify:
        sha=subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()
        if sha!=WPT["revision"]:raise ValueError(f"unexpected WPT commit {sha}")
    for i,spec in enumerate(WPT["tests"],1):
        p=spec["path"];r=spec["reference"]
        assert p.endswith(".html") and r.endswith(".html")
        raw=(root/p).read_bytes();ref=(root/r).read_bytes()
        matches=guarded(raw,{})
        if len(matches)!=1 or (root/p).parent.joinpath(matches[0]).resolve()!=(root/r).resolve():
            raise ValueError("reference path mismatch: "+p)
        guarded(ref,{})
        name=re.sub(r"[^a-z0-9-]","-",Path(p).stem.lower())
        yield dict(id=f"wpt-{i:02d}-{name}",group=spec["group"],title=Path(p).stem,
            kind="wpt",origin="WPT",expectation="match",test=raw.decode("utf-8"),
            reference=ref.decode("utf-8"),source_path=p,reference_path=r,
            source_revision=WPT["revision"],source_sha256=digest(raw),reference_sha256=digest(ref),
            min_green=16 if "variables/" in p else 2500,files={})

def main(out,wpt,verify=True):
    out.mkdir(parents=True,exist_ok=True)
    (out/"oracles").mkdir(exist_ok=True);cases=[];pages=[]
    for c in [*CASES,*wpt_cases(wpt,verify)]:
        key=c["id"];meta={k:v for k,v in c.items() if k not in ("test","reference","files")}
        for side in ("test","ref"):
            page=key+"--"+side
            dst=out/page;dst.mkdir(exist_ok=True)
            raw=c["test" if side=="test" else "reference"].encode("utf-8")
            files=c["files"] if side=="test" else {}
            guarded(raw,files)
            (dst/"index.html").write_bytes(raw)
            assets=[]
            for name,data in files.items():
                assert re.fullmatch(r"sheet-\d\d\.css",name)
                content=data.encode();(dst/name).write_bytes(content)
                assets.append(dict(file=name,sha256=digest(content)))
            pages.append(dict(id=page,case=key,side=side,status="ready",sha256=digest(raw),resources=assets))
        if c["kind"]=="geometry":
            im=Image.new("RGB",(W,H),"white");d=ImageDraw.Draw(im)
            for x,y,w,h,col in c["rectangles"]:
                assert w>0 and h>0 and 0<=x<x+w<=W and 0<=y<y+h<=H
                d.rectangle((x,y,x+w-1,y+h-1),fill=col)
            im.save(out/"oracles"/(key+".png"))
        cases.append(meta)
    assert len(set(c["id"] for c in cases))==len(cases)
    (out/"cases.json").write_text(json.dumps(cases,indent=2)+"\n")
    (out/"manifest.json").write_text(json.dumps(pages,indent=2)+"\n")
    print(f"C01 generated {len(cases)} pairs, including {sum(c['origin']=='WPT' for c in cases)} pinned WPT pairs; {len(pages)} documents")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path);p.add_argument("wpt",type=Path)
    p.add_argument("--local-unverified-wpt",action="store_true",help="for local harness development only")
    a=p.parse_args();main(a.out,a.wpt,not a.local_unverified_wpt)
