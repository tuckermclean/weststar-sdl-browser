#!/usr/bin/env python3
"""Independent, script-free composition fixtures, reusing C01's validated oracle machinery."""
import sys, json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"c01"))
import cases as c
import generate as g
from cases import B,G,R,rect,geometry,text,div
# Preserve both C01 harness controls and the two text failures for continuity.
prior={x["id"]:x for x in c.CASES}
c.CASES[:]=[prior["control-different"]]
def box(id,style="",body=""):
    return div(style,body,f'id="{id}"')
def color(id,w,h,fill=G,extra=""):
    return box(id,f"width:{w}px;height:{h}px;background:{fill};{extra}")
def geo(id,group,title,body,rs,css=""):
    geometry(id,group,title,body,rs,css)
geo("control-match","harness","Trace calibration: direct border box",color("calibration",100,80),[rect(0,0,100,80)])
c.CASES[-1]["reference"]=c.CASES[-1]["test"]
geo("flex-in-grid","composition","Flex children size against resolved grid track",
    box("grid","display:grid;width:240px;grid-template-columns:160px 80px;grid-template-rows:40px",
        box("flex","display:flex",box("a","flex:1;background:"+B)+box("b","flex:1;background:"+G))+box("c","background:"+R)),
    [rect(0,0,80,40,B),rect(80,0,80,40),rect(160,0,80,40,R)])
geo("grid-in-flex","composition","Grid tracks size against resolved flex width",
    box("flex","display:flex;width:240px;height:40px",
        box("grid","flex:1;display:grid;grid-template-columns:1fr 2fr;min-width:0",box("a","background:"+B)+box("b","background:"+G))+color("c",60,40,R)),
    [rect(0,0,60,40,B),rect(60,0,120,40),rect(180,0,60,40,R)])
geo("nested-percent-padding","composition","Percentage width inside padded border-box grid item",
    box("grid","display:grid;width:240px;grid-template-columns:200px 40px",
        box("item","padding:10px;box-sizing:border-box",box("child","width:50%;height:30px;background:"+G))+color("side",40,50,B)),
    [rect(10,10,90,30),rect(200,0,40,50,B)])
geo("flex-wrap-grid","composition","Wrapped flex rows containing a fixed grid",
    box("flex","display:flex;width:150px;flex-wrap:wrap;gap:10px",
        box("grid","width:70px;height:40px;display:grid;grid-template-columns:20px 50px",box("a","background:"+B)+box("b","background:"+G))+color("c",70,40,R)+color("d",70,40)),
    [rect(0,0,20,40,B),rect(20,0,50,40),rect(80,0,70,40,R),rect(0,50,70,40)])
geo("nested-column","composition","Column flex distributes vertical space around row flex",
    box("outer","display:flex;flex-direction:column;width:120px;height:120px",
        color("head",120,30,R)+box("row","display:flex;flex:1",box("a","flex:1;background:"+B)+box("b","flex:2;background:"+G))),
    [rect(0,0,120,30,R),rect(0,30,40,90,B),rect(40,30,80,90)])
geo("flex-min-auto","intrinsic","Automatic minimum prevents shrinking below child width",
    box("flex","display:flex;width:100px",box("item","flex:1 1 0;background:"+B,color("child",80,40,G))+color("side",60,40,R,"flex:none")),
    [rect(0,0,80,40,G),rect(80,0,60,40,R)])
geo("flex-min-zero","intrinsic","Explicit zero minimum permits flex shrink and visible child overflow",
    box("flex","display:flex;width:100px",box("item","flex:1 1 0;min-width:0;overflow:hidden",color("child",80,40,G))+color("side",60,40,R,"flex:none")),
    [rect(0,0,40,40,G),rect(40,0,60,40,R)])
geo("grid-min-auto","intrinsic","Automatic track minimum expands beyond container",
    box("grid","display:grid;width:100px;grid-template-columns:1fr 60px",box("item","",color("child",80,40,G))+color("side",60,40,R)),
    [rect(0,0,80,40),rect(80,0,60,40,R)])
geo("grid-min-zero","intrinsic","minmax(0,1fr) allows narrower track with clipped contents",
    box("grid","display:grid;width:100px;grid-template-columns:minmax(0,1fr) 60px",box("item","overflow:hidden",color("child",80,40,G))+color("side",60,40,R)),
    [rect(0,0,40,40),rect(40,0,60,40,R)])
geo("grid-auto-fit-gap","intrinsic","Collapsed auto-fit track does not preserve its gap",
    box("grid","display:grid;width:220px;grid-template-columns:repeat(auto-fit,minmax(60px,1fr));gap:20px;grid-auto-rows:40px",box("a","background:"+B)+box("b","background:"+G)),
    [rect(0,0,100,40,B),rect(120,0,100,40)])
geo("grid-auto-fill-gap","intrinsic","Auto-fill retains an unused track",
    box("grid","display:grid;width:220px;grid-template-columns:repeat(auto-fill,minmax(60px,1fr));gap:20px;grid-auto-rows:40px",box("a","background:"+B)+box("b","background:"+G)),
    [rect(0,0,60,40,B),rect(80,0,60,40)])
geo("float-bfc","flow","Flow-root contains a floated child; following block follows its bottom",
    box("bfc","display:flow-root;width:150px",color("float",80,60,B,"float:left"))+color("after",100,30),
    [rect(0,0,80,60,B),rect(0,60,100,30)])
geo("float-flex-item","flow","Float inside flex item still contributes to its automatic height",
    box("flex","display:flex;width:180px",box("item","width:100px",color("float",70,60,B,"float:left"))+box("side","width:80px;background:"+G))+color("after",100,20,R),
    [rect(0,0,70,60,B),rect(100,0,80,60),rect(0,60,100,20,R)])
geo("table-grid","flow","Fixed-layout table inside grid track",
    box("grid","display:grid;grid-template-columns:160px 40px",
        '<table id="table" style="width:100%;table-layout:fixed;border-spacing:0"><col style="width:60px"><col><tr><td id="a" style="height:40px;padding:0;background:'+B+'"></td><td id="b" style="padding:0;background:'+G+'"></td></tr></table>'+color("side",40,40,R)),
    [rect(0,0,60,40,B),rect(60,0,100,40),rect(160,0,40,40,R)])
geo("relative-grid-absolute","position","Absolute descendant anchored to positioned grid item",
    box("grid","display:grid;width:180px;grid-template-columns:60px 120px;grid-template-rows:80px",
        box("left","background:"+B)+box("anchor","position:relative",color("abs",50,30,G,"position:absolute;right:10px;bottom:10px"))),
    [rect(0,0,60,80,B),rect(120,40,50,30)])
geo("nested-clip","position","Overflow clipping clips absolutely positioned descendant",
    box("clip","position:relative;width:120px;height:80px;overflow:hidden",color("inner",100,60,G,"position:absolute;left:60px;top:40px")),
    [rect(60,40,60,40)])
geo("nested-stack","position","Child z-index cannot escape parent stacking context",
    box("low","position:absolute;left:0;top:0;width:120px;height:80px;z-index:1",color("high-child",100,60,B,"position:absolute;left:0;top:0;z-index:99"))+color("high-sibling",100,60,G,"position:absolute;left:40px;top:20px;z-index:2"),
    [rect(0,0,100,60,B),rect(40,20,100,60)])
geo("pseudo-flex","paint","Generated pseudo-element participates as a flex item",
    box("flex","display:flex;width:140px",color("child",80,40,G)),[rect(0,0,60,40,B),rect(60,0,80,40)],
    "#flex::before{content:'';width:60px;height:40px;background:"+B+"}")
geo("cascade-responsive-nested","cascade","Media-selected custom property sizes nested grid item",
    box("outer","width:200px;--size:20px",box("grid","display:grid;grid-template-columns:var(--size) 100px;grid-auto-rows:40px",box("a","background:"+B)+box("b","background:"+G))),
    [rect(0,0,80,40,B),rect(80,0,100,40)],"@media(min-width:700px){#outer{--size:80px!important}}")
geo("calc-grid-percent","cascade","Mixed calc and relative sizing after grid resolution",
    box("grid","display:grid;grid-template-columns:200px 40px",box("item","",box("a","width:calc(50% - 10px);height:40px;background:"+G))+color("side",40,40,B)),
    [rect(0,0,90,40),rect(200,0,40,40,B)])
text("inline-inherited","inline","C01 inherited italic with named inline child",
    '<p id="parent" style="font-family:sans-serif;font-style:italic"><span id="child">Typed words</span></p>',
    '<p style="font-family:sans-serif;font-style:italic">Typed words</p>')
text("inline-zero-size","inline","C01 zero-sized child does not contribute visible ink",
    '<p id="parent"><span id="child" style="font-size:0;line-height:0">Invisible</span>Visible</p>',
    '<p>Visible</p>')
text("inline-in-flex","inline","Inherited italic through inline child inside flex item",
    '<div id="flex" style="display:flex;font-style:italic"><div id="item"><span id="child">Typed words</span></div></div>',
    '<div style="display:flex;font-style:italic"><div>Typed words</div></div>')
text("inline-color","inline","Inherited color through multiple inline descendants",
    '<p id="parent" style="color:green"><span id="a"><span id="b">Green lettering</span></span></p>',
    '<p style="color:green">Green lettering</p>')
if __name__=="__main__":
    # Use C01's original generation, safety guards, and explicit PNG oracles,
    # but no WPT source checkout: this suite covers deliberate compositions.
    g.wpt_cases=lambda *_: []
    g.main(Path(sys.argv[1]),None,False)
