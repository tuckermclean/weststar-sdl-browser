"""Original C01 fixtures: operation under test vs a simple reference.

Geometry expectations are independently calculated as ordered integer
rectangles, not obtained by capturing either browser. All use an 800x480
white viewport. Text fixtures use same-engine reftests and ink guards.
"""
W,H=800,480
G="#008000"; B="#2468ac"; R="#e08020"; K="#222222"
CASES=[]
BASE="html,body{margin:0;padding:0;background:white;color:#222}body{font:16px/20px serif}"
def doc(body,css="",head=""):
    return f'<!doctype html><html><head><meta charset="utf-8">{head}<style>{BASE}{css}</style></head><body>{body}</body></html>'
def div(style="",body="",attrs=""):
    return f'<div style="{style}" {attrs}>{body}</div>'
def rect(x,y,w,h,c=G):return [x,y,w,h,c]
def blocks(rs):return "".join(div(f"position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;background:{c}") for x,y,w,h,c in rs)
def geometry(key,group,title,body,rs,css="",head="",files=None):
    # Reference does not reproduce the feature under test; simple pixel geometry.
    CASES.append(dict(id=key,group=group,title=title,origin="original",kind="geometry",
        expectation="match",test=doc(body,css,head),reference=doc(blocks(rs)),rectangles=rs,files=files or {}))
def text(key,group,title,test,reference,css="",expectation="match",min_ink=50):
    CASES.append(dict(id=key,group=group,title=title,origin="original",kind="text",
        expectation=expectation,test=doc(test,css),reference=doc(reference,css),min_ink=min_ink,files={}))
# Harness controls (not scored as conformance cases).
geometry("control-match","harness","Identical solid rectangle",div("width:100px;height:80px;background:#008000"),[rect(0,0,100,80)])
CASES[-1]["reference"]=CASES[-1]["test"]
text("control-different","harness","Different visible text must not match","<p>MMMMMMMM</p>","<p>iiiiiiii</p>",expectation="mismatch")
# HTML parsing
text("html-entities","html","Named and numeric character references","<p>A&amp;B &#67; &lt;D&gt; Caf&#233;</p>","<p>A&B C &lt;D&gt; Café</p>")
text("html-implied-p","html","Implicit paragraph end tags","<p>First<p>Second","<p>First</p><p>Second</p>","p{margin:0}")
text("html-implied-li","html","Implicit list item end tags","<ul><li>First<li>Second</ul>","<ul><li>First</li><li>Second</li></ul>")
text("html-attribute-case","html","Case-insensitive HTML attributes and tag names","<DIV CLASS=mark>Capitalized</DIV>","<div class=mark>Capitalized</div>",".mark{color:green}")
# Cascade and selectors
for key,title,css in [
 ("cascade-specificity","ID overrides class and element","div{background:orange}.box{background:blue}#target{background:#008000}"),
 ("cascade-order","Equal-specificity source order",".box{background:red}.box{background:#008000}"),
 ("cascade-important","Important overrides ID specificity","#target{background:red}.box{background:#008000!important}"),
 ("cascade-layer","Unlayered declaration wins over a layer","@layer base{#target{background:red}}.box{background:#008000}"),
 ("cascade-selector","Child and attribute selector",".box{background:red}body > [data-value=ok]{background:#008000}"),
 ("cascade-is","Functional selector :is()", ".box{background:red}:is(#target,.other){background:#008000}"),
 ("cascade-var","Custom property substitution",":root{--fill:#008000}.box{background:red;background:var(--fill)}"),
 ("cascade-var-fallback","Custom property fallback",".box{background:red;background:var(--missing,#008000)}"),
]:
    geometry(key,"cascade",title,'<div id="target" class="box" data-value="ok" style="width:100px;height:60px"></div>',[rect(0,0,100,60)],css)
geometry("cascade-inherit","cascade","Inherited color via currentColor",div("color:#008000",div("width:100px;height:60px;background:currentColor")),[rect(0,0,100,60)])
geometry("cascade-linked","cascade","External CSS",'<div class=external></div>',[rect(0,0,100,60)],head='<link rel="stylesheet" href="sheet-00.css">',files={"sheet-00.css":".external{width:100px;height:60px;background:#008000}"})
# Box model
geometry("box-percent","box","Percentage width of containing block",div("width:200px",div("width:50%;height:60px;background:#008000")),[rect(0,0,100,60)])
geometry("box-border-box","box","Border-box sizing and border painting",div("width:100px;height:60px;box-sizing:border-box;padding:10px;border:5px solid #2468ac;background:#008000"),[rect(0,0,100,60,B),rect(5,5,90,50)])
geometry("box-min-max","box","Min/max width clamp",div("width:200px;min-width:20px;max-width:100px;height:60px;background:#008000"),[rect(0,0,100,60)])
geometry("box-margin-collapse","box","Adjacent positive vertical margins collapse",div("width:100px;height:40px;background:#2468ac;margin-bottom:20px")+div("width:100px;height:40px;background:#008000;margin-top:30px"),[rect(0,0,100,40,B),rect(0,70,100,40)])
geometry("box-auto-center","box","Auto horizontal margins",div("width:200px",div("width:100px;height:60px;margin:0 auto;background:#008000")),[rect(50,0,100,60)])
# Text and inline
text("inline-whitespace","inline","Collapse consecutive ASCII whitespace","<p>A   B\n C\t D</p>","<p>A B C D</p>")
text("inline-inherited","inline","Inherited font family and style","<p style='font-family:sans-serif;font-style:italic'><span>Typed words</span></p>","<p style='font-family:sans-serif;font-style:italic'>Typed words</p>")
text("inline-family-distinct","inline","Serif and sans-serif actually differ","<p style='font:24px serif'>Wavy writing iii WWW</p>","<p style='font:24px sans-serif'>Wavy writing iii WWW</p>",expectation="mismatch")
text("inline-bold-distinct","inline","Regular and bold actually differ","<p style='font:24px serif'>Bold writing iii WWW</p>","<p style='font:bold 24px serif'>Bold writing iii WWW</p>",expectation="mismatch")
text("inline-zero-size","inline","Zero font-size has no visible ink","<p><span style='font-size:0;line-height:0'>Invisible</span>Visible</p>","<p>Visible</p>")
# Floats and tables
geometry("float-clear","flow","Clearance below float",div("float:left;width:60px;height:70px;background:#2468ac")+div("clear:both;width:100px;height:30px;background:#008000"),[rect(0,0,60,70,B),rect(0,70,100,30)])
geometry("float-right","flow","Right floated box",div("width:200px",div("float:right;width:60px;height:40px;background:#008000")),[rect(140,0,60,40)])
geometry("table-fixed","table","Fixed table column widths",'<table style="width:180px;table-layout:fixed;border-spacing:0"><col style="width:60px"><col><tr><td style="height:40px;padding:0;background:#2468ac"></td><td style="padding:0;background:#008000"></td></tr></table>',[rect(0,0,60,40,B),rect(60,0,120,40)])
geometry("table-colspan","table","Colspan across fixed-width columns",'<table style="width:160px;table-layout:fixed;border-spacing:0"><tr><td colspan="2" style="height:30px;padding:0;background:#008000"></td></tr><tr><td style="height:40px;padding:0;background:#2468ac"></td><td style="padding:0;background:#e08020"></td></tr></table>',[rect(0,0,160,30),rect(0,30,80,40,B),rect(80,30,80,40,R)])
# Positioning and stacking
geometry("position-absolute","position","Absolute child containing block",div("position:relative;margin-left:40px;width:180px;height:100px",div("position:absolute;left:20px;top:30px;width:100px;height:60px;background:#008000")),[rect(60,30,100,60)])
geometry("position-fixed","position","Fixed box attached to viewport",div("height:200px")+div("position:fixed;left:40px;top:20px;width:100px;height:60px;background:#008000"),[rect(40,20,100,60)])
geometry("position-relative","position","Relative offset without moving following block",div("position:relative;left:30px;top:10px;width:60px;height:40px;background:#2468ac")+div("width:100px;height:30px;background:#008000"),[rect(0,40,100,30),rect(30,10,60,40,B)])
geometry("position-zindex","position","Overlapping siblings honor z-index",div("position:absolute;left:10px;top:10px;width:100px;height:60px;background:#008000;z-index:2")+div("position:absolute;left:40px;top:30px;width:100px;height:60px;background:#2468ac;z-index:1"),[rect(40,30,100,60,B),rect(10,10,100,60)])
# Flexbox
def flex(key,title,parent,children,rs):
    geometry(key,"flex",title,div("display:flex;"+parent,"".join(div(s) for s in children)),rs)
flex("flex-row","Horizontal flex items","width:200px",["flex:0 0 60px;height:40px;background:#2468ac","flex:0 0 100px;height:40px;background:#008000"],[rect(0,0,60,40,B),rect(60,0,100,40)])
flex("flex-grow","Distribute free space by flex-grow","width:180px",["flex:1 1 0;height:40px;background:#2468ac","flex:2 1 0;height:40px;background:#008000"],[rect(0,0,60,40,B),rect(60,0,120,40)])
flex("flex-shrink","Shrink proportional flex bases","width:120px",["flex:0 1 100px;min-width:0;height:40px;background:#2468ac","flex:0 1 100px;min-width:0;height:40px;background:#008000"],[rect(0,0,60,40,B),rect(60,0,60,40)])
flex("flex-gap-wrap","Gap participates in line wrapping","width:150px;flex-wrap:wrap;gap:10px",["width:70px;height:30px;background:#2468ac","width:70px;height:30px;background:#008000","width:70px;height:30px;background:#e08020"],[rect(0,0,70,30,B),rect(80,0,70,30),rect(0,40,70,30,R)])
flex("flex-align","Center items along both axes","width:200px;height:100px;justify-content:center;align-items:center",["width:100px;height:40px;background:#008000"],[rect(50,30,100,40)])
flex("flex-order","Visual order independent of markup","width:160px",["order:2;width:80px;height:40px;background:#2468ac","order:1;width:80px;height:40px;background:#008000"],[rect(0,0,80,40),rect(80,0,80,40,B)])
# Grid
def grid(key,title,parent,children,rs):
    geometry(key,"grid",title,div("display:grid;"+parent,"".join(div(s) for s in children)),rs)
grid("grid-tracks","Explicit pixel track sizing","grid-template-columns:60px 100px;grid-template-rows:40px",["background:#2468ac","background:#008000"],[rect(0,0,60,40,B),rect(60,0,100,40)])
grid("grid-fr","Fractional tracks","width:180px;grid-template-columns:1fr 2fr;grid-template-rows:40px",["background:#2468ac","background:#008000"],[rect(0,0,60,40,B),rect(60,0,120,40)])
grid("grid-gap","Grid gap between tracks","grid-template-columns:60px 100px;grid-template-rows:40px;column-gap:10px",["background:#2468ac","background:#008000"],[rect(0,0,60,40,B),rect(70,0,100,40)])
grid("grid-placement","Explicit row and column placement","grid-template-columns:60px 100px;grid-template-rows:30px 40px",["grid-column:2;grid-row:2;background:#008000","grid-column:1;grid-row:1;background:#2468ac"],[rect(60,30,100,40),rect(0,0,60,30,B)])
grid("grid-span","Item spanning two tracks","grid-template-columns:60px 100px;grid-template-rows:30px 40px",["grid-column:1 / span 2;background:#008000","background:#2468ac","background:#e08020"],[rect(0,0,160,30),rect(0,30,60,40,B),rect(60,30,100,40,R)])
grid("grid-auto-fit","Responsive repeat(auto-fit)","width:180px;grid-template-columns:repeat(auto-fit,minmax(60px,1fr));grid-auto-rows:40px",["background:#2468ac","background:#008000"],[rect(0,0,90,40,B),rect(90,0,90,40)])
# Modern sizing and media
for key,title,css in [
 ("responsive-media","Media queries use viewport width",".box{background:red}@media (min-width:700px){.box{background:#008000}}@media (max-width:600px){.box{background:red}}"),
 ("responsive-supports","Supports condition is evaluated",".box{background:red}@supports (display:block){.box{background:#008000}}"),
]:
    geometry(key,"responsive",title,'<div class=box style="width:100px;height:60px"></div>',[rect(0,0,100,60)],css)
for key,title,width in [("responsive-vw","Viewport units","12.5vw"),("responsive-calc","Mixed percentage and pixel calc()","calc(50% - 20px)"),("responsive-min","min() function","min(100px, 90%)"),("responsive-max","max() function","max(100px, 20%)"),("responsive-clamp","clamp() function","clamp(80px, 50%, 100px)")]:
    geometry(key,"responsive",title,div("width:240px",div(f"width:{width};height:60px;background:#008000")),[rect(0,0,100,60)])
# Painting
geometry("paint-overflow","paint","Overflow clipping",div("width:100px;height:60px;overflow:hidden",div("width:180px;height:90px;background:#008000")),[rect(0,0,100,60)])
geometry("paint-display-none","paint","display:none has no geometry or paint",div("display:none;width:200px;height:100px;background:#e08020")+div("width:100px;height:60px;background:#008000"),[rect(0,0,100,60)])
geometry("paint-pseudo","paint","Generated pseudo-element painted as a box",'<div class=box></div>',[rect(0,0,100,60)],".box::before{content:'';display:block;width:100px;height:60px;background:#008000}")
geometry("paint-gradient","paint","Hard-stop linear gradient",div("width:100px;height:60px;background:linear-gradient(to right,#2468ac 0%,#2468ac 50%,#008000 50%,#008000 100%)"),[rect(0,0,50,60,B),rect(50,0,50,60)])
