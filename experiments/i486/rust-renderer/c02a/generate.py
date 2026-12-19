#!/usr/bin/env python3
"""Merge unchanged C01 and C02 corpora, then add held-out and cache pressure cases."""
import hashlib,json,shutil,struct,sys
from pathlib import Path
from PIL import Image,ImageDraw
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"c01"))
import cases as c
import generate as g
from cases import geometry,text,div,rect,G,B,R
def box(id,style,body=""):return div(style,body,f'id="{id}"')
def color(id,w,h,fill=G,extra=""):return box(id,f"width:{w}px;height:{h}px;background:{fill};{extra}")
def extra(out):
    c.CASES.clear()
    geometry("nested-flex-auto-row","heldout","Auto grid row sized by adjacent item stretches nested flex",
        box("grid","display:grid;grid-template-columns:120px 80px",box("flex","display:flex",box("a","flex:1;background:"+G)+box("b","flex:1;background:"+B))+color("c",80,50,R)),
        [rect(0,0,60,50,G),rect(60,0,60,50,B),rect(120,0,80,50,R)])
    geometry("nested-grid-flex-padded","heldout","Stretched flex item uses its grid content height excluding padding",
        box("flex","display:flex;width:200px;height:60px",box("grid","flex:1;min-width:0;display:grid;grid-template-columns:1fr 1fr;padding:10px",box("a","background:"+G)+box("b","background:"+B))+color("c",80,60,R,"flex:none")),
        [rect(10,10,50,40,G),rect(60,10,50,40,B),rect(120,0,80,60,R)])
    geometry("nested-flex-align-start","heldout","Nonstretched flex grid item remains at its intrinsic height",
        box("grid","display:grid;width:200px;grid-template-columns:120px 80px;grid-template-rows:60px;align-items:start",
            box("flex","display:flex",color("a",60,20,G)+color("b",60,20,B))+color("c",80,60,R)),
        [rect(0,0,60,20,G),rect(60,0,60,20,B),rect(120,0,80,60,R)])
    geometry("fr-min-width-zero","heldout","Grid item explicit zero minimum permits track shrink",
        box("grid","display:grid;width:100px;grid-template-columns:1fr 60px",box("item","min-width:0;overflow:hidden",color("child",80,40,G))+color("side",60,40,R)),
        [rect(0,0,40,40),rect(40,0,60,40,R)])
    geometry("fr-auto-overflow-hidden","heldout","Scrollable overflow suppresses the automatic minimum",
        box("grid","display:grid;width:100px;grid-template-columns:1fr 60px",box("item","overflow:hidden",color("child",80,40,G))+color("side",60,40,R)),
        [rect(0,0,40,40),rect(40,0,60,40,R)])
    text("font-normal-variation","heldout","Variation-only description preserves nondefault size, family and style",
        '<p style="font:italic bold 23px serif"><span style="font-variation-settings:normal">Typed words</span></p>',
        '<p style="font:italic bold 23px serif">Typed words</p>')
    text("zero-font-restored","heldout","A nonzero nested font size overrides zero-sized ancestor",
        '<p><span style="font-size:0">Silent<span style="font-size:16px">Visible</span>Silent</span></p>',
        '<p>Visible</p>')
    g.wpt_cases=lambda *_: []
    g.main(out,None,False)

def assets(out):
    cases=[];pages=[]
    for key,count in (("cache-pressure",5),("cache-reuse",2)):
        rects=[];html=[]
        test=out/(key+"--test");ref=out/(key+"--ref")
        test.mkdir(parents=True,exist_ok=True);ref.mkdir(parents=True,exist_ok=True)
        colors=["#2468ac","#008000","#e08020","#aa2266","#6b5299"]
        for i in range(count):
            col=colors[i if key=="cache-pressure" else 0]
            name=f"asset-c02a-{i if key=='cache-pressure' else 0}.png"
            x=20+i*120;y=20;w=h=64
            if not (test/name).exists():
                im=Image.new("RGBA",(768,768),col)
                im.save(test/name)
                rr,gg,bb,aa=im.split()
                (test/(name+".bgra")).write_bytes(struct.pack("<II",768,768)+Image.merge("RGBA",(bb,gg,rr,aa)).tobytes())
            rects.append(rect(x,y,w,h,col))
            html.append(f'<img src="{name}" style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px">')
        # All sources are generated, static, local, and known by name.
        for dest,body,side in ((test,"".join(html),"test"),(ref,c.blocks(rects),"ref")):
            raw=c.doc(body).encode()
            (dest/"index.html").write_bytes(raw)
            pages.append(dict(id=dest.name,case=key,side=side,status="ready",sha256=hashlib.sha256(raw).hexdigest(),asset_test=True))
        im=Image.new("RGB",(800,480),"white");dr=ImageDraw.Draw(im)
        for x,y,w,h,col in rects:dr.rectangle((x,y,x+w-1,y+h-1),fill=col)
        im.save(out/"oracles"/(key+".png"))
        cases.append(dict(id=key,group="cache",title=key,kind="geometry",origin="original",expectation="match",rectangles=rects))
    return cases,pages

def main(root,one,two,extras,real):
    root.mkdir(exist_ok=True,parents=True);(root/"oracles").mkdir(exist_ok=True)
    extra(extras)
    cases=[];pages=[]
    for label,path in (("c01",one),("c02",two),("heldout",extras)):
        for row in json.loads((path/"cases.json").read_text()):
            old=row["id"];new=f"{label}-{old}";row.update(id=new,suite=label);cases.append(row)
            if row["kind"]=="geometry":shutil.copyfile(path/"oracles"/(old+".png"),root/"oracles"/(new+".png"))
        for p in json.loads((path/"manifest.json").read_text()):
            old=p["id"];new=f"{label}-{old}";p.update(id=new,case=f"{label}-{p['case']}",suite=label)
            shutil.copytree(path/old,root/new,dirs_exist_ok=True);pages.append(p)
    assetcases,assetpages=assets(root)
    cases.extend(dict(c,suite="cache") for c in assetcases);pages.extend(assetpages)
    for key in ("wikipedia-486","zen-213","zen-214","zen-218"):
        m=real/key/"manifest.json"
        if m.is_file():
            row=json.loads(m.read_text())
            shutil.copytree(real/key,root/key,dirs_exist_ok=True)
        else:row=dict(id=key,status="missing",error="capture did not finish")
        pages.append(dict(row,real=True))
    (root/"cases.json").write_text(json.dumps(cases,indent=2))
    (root/"manifest.json").write_text(json.dumps(pages,indent=2))
    print("C02a fixtures",len(cases),"pages",len(pages))
if __name__=="__main__":main(*map(Path,sys.argv[1:]))
