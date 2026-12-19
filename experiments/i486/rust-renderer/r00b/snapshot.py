#!/usr/bin/env python3
"""Asset-inclusive offline replay. Keep source asset bytes for reference and
Stele, provide a separately labelled host-decoded raster cache for Weststar."""
import argparse, base64, hashlib, io, json, re, struct, time, traceback
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urldefrag, unquote_to_bytes
import requests
from bs4 import BeautifulSoup
import tinycss2
from PIL import Image

HERE=Path(__file__).resolve().parent
LIMIT=256*1024
MAX_DOWNLOAD=4*1024*1024
TOTAL=48*1024*1024
MAX_RES=240
HOSTS={"en.wikipedia.org","upload.wikimedia.org","thumb.wikimedia.org","commons.wikimedia.org","meta.wikimedia.org","bits.wikimedia.org",
       "csszengarden.com","www.csszengarden.com","fonts.googleapis.com","fonts.gstatic.com","use.typekit.net","p.typekit.net",
       "news.ycombinator.com","ycombinator.com","www.ycombinator.com","www.gutenberg.org","gutenberg.org"}
session=requests.Session()
session.headers.update({"User-Agent":"Monolith-R00b/0.1 (noncommercial browser compatibility testing; https://github.com/tuckermclean/weststar-sdl-browser)","Accept-Language":"en"})
Image.MAX_IMAGE_PIXELS=12_000_000
def sha(b):return hashlib.sha256(b).hexdigest()
def fetch(url,limit=MAX_DOWNLOAD):
    for _ in range(7):
        u=urlsplit(url)
        if u.scheme=="http" and u.hostname in HOSTS: url="https"+url[4:];u=urlsplit(url)
        if u.scheme!="https" or u.hostname not in HOSTS or u.username or u.password or u.port not in (None,443):
            raise ValueError("not permitted asset origin: "+str(u.hostname))
        with session.get(url,timeout=(8,18),stream=True,allow_redirects=False) as r:
            if r.is_redirect:
                url=urljoin(url,r.headers["Location"]);continue
            r.raise_for_status()
            b=bytearray()
            for chunk in r.iter_content(65536):
                b.extend(chunk)
                if len(b)>limit:raise ValueError("download cap")
            return bytes(b),r.url,r.headers.get("Content-Type","")
    raise ValueError("redirect cap")

EXT={"image/png":"png","image/jpeg":"jpg","image/gif":"gif","image/webp":"webp","image/svg+xml":"svg",
     "image/avif":"avif","image/x-icon":"ico","image/vnd.microsoft.icon":"ico","image/bmp":"bmp",
     "font/woff":"woff","font/woff2":"woff2","font/ttf":"ttf","font/otf":"otf",
     "application/font-woff":"woff","application/font-woff2":"woff2","application/vnd.ms-fontobject":"eot",
     "application/x-font-ttf":"ttf","application/x-font-opentype":"otf"}
def raster(raw,path):
    try:
        with Image.open(io.BytesIO(raw)) as im:
            if im.width*im.height*4>4*1024*1024:raise ValueError("native raster cap (4 MiB)")
            w,h=im.size
            # Pillow's RGBa converts to premultiplied alpha, then swap R/B.
            rr,gg,bb,aa=im.convert("RGBA").convert("RGBa").split()
            pixels=Image.merge("RGBA",(bb,gg,rr,aa)).tobytes()
            path.write_bytes(struct.pack("<II",w,h)+pixels)
            return {"native_raster":path.name,"width":w,"height":h,"decoded_bytes":len(pixels),"native_sha256":sha(path.read_bytes())}
    except Exception as exc:return {"native_raster_error":str(exc)}

def urlvalue(t):
    if t.type in ("url","string"):return t.value
    if t.type=="function" and t.lower_name=="url":
        a=[x for x in t.arguments if x.type not in ("whitespace","comment")]
        if len(a)==1 and a[0].type=="string":return a[0].value
        return tinycss2.serialize(t.arguments).strip()
    return None

class Capture:
    def __init__(self,dst,m):
        self.dst=dst;self.m=m;self.cache={};self.css_cache={};self.total=0;self.sheet_count=0;self.csstotal=0;self.deadline=time.monotonic()+150
    def asset(self,url,base):
        if not url or url.startswith("#"):return url
        target=urljoin(base,url);target,frag=urldefrag(target)
        if target in self.cache:return self.cache[target]+("#"+frag if frag else "") if self.cache[target] else "missing-asset"
        rec={"kind":"asset","url":target[:500] if target.startswith("data:") else target}
        self.m["resources"].append(rec); self.cache[target]=None
        try:
            if time.monotonic()>self.deadline or len(self.cache)>MAX_RES or self.total>=TOTAL:raise ValueError("page resource budget")
            if target.startswith("data:"):
                meta,body=target[5:].split(",",1);mime=meta.split(";")[0]
                raw=base64.b64decode(body,validate=True) if ";base64" in meta else unquote_to_bytes(body)
                if len(raw)>MAX_DOWNLOAD:raise ValueError("data cap")
                final="data:"
            else:raw,final,mime=fetch(target)
            mime=mime.split(";")[0].lower().strip()
            ext=EXT.get(mime)
            if not ext and mime=="application/octet-stream":
                ext=Path(urlsplit(final).path).suffix.lower().lstrip(".")
                if ext not in set(EXT.values()):ext=None
            if not ext:raise ValueError("unsupported asset MIME: "+mime)
            if self.total+len(raw)>TOTAL:raise ValueError("page byte budget")
            name="asset-"+sha(raw)[:20]+"."+ext
            path=self.dst/name;path.write_bytes(raw)
            rec.update(file=name,final_url=final,mime=mime,sha256=sha(raw),bytes=len(raw))
            self.total+=len(raw);self.cache[target]=name
            if ext in ("png","jpg","gif","webp","avif","ico","bmp"):
                rec.update(raster(raw,self.dst/(name+".bgra")))
            else:rec["native_raster_error"]="font or vector asset; no native raster conversion"
            return name+("#"+frag if frag else "")
        except Exception as exc:
            rec["error"]=str(exc);return "missing-asset"
    def walk(self,tokens,base):
        result=[]
        for t in tokens or []:
            if t.type=="error":
                self.m["omissions"]["css_parse_errors"]+=1;continue
            if t.type=="comment":continue
            if t.type=="url" or (t.type=="function" and t.lower_name=="url"):
                u=urlvalue(t)
                if u is None:u=""
                value=self.asset(u,base)
                result.extend(tinycss2.parse_component_value_list("url("+json.dumps(value,ensure_ascii=True)+")"));continue
            for attr in ("prelude","content","arguments","value"):
                v=getattr(t,attr,None)
                if isinstance(v,list):setattr(t,attr,self.walk(v,base))
            result.append(t)
        return result
    def css(self,src,base,stack=(),decl=False):
        if decl:return tinycss2.serialize(self.walk(tinycss2.parse_component_value_list(src),base))
        out=[]
        for t in tinycss2.parse_stylesheet(src,skip_comments=True,skip_whitespace=False):
            if t.type=="at-rule" and t.lower_at_keyword=="import":
                pre=[x for x in t.prelude if x.type not in ("whitespace","comment")]
                u=urlvalue(pre[0]) if pre else None
                if not u:
                    self.m["omissions"]["css_imports_missing"]+=1;continue
                target=urljoin(base,u)
                tail=tinycss2.serialize(t.prelude[t.prelude.index(pre[0])+1:]).strip()
                try:
                    if target in stack or len(stack)>=8:raise ValueError("import cycle/depth")
                    imported=self.sheet(target,stack)
                    if re.search(r"\b(layer|supports)\b",tail,re.I):raise ValueError("layer/supports import not flattened")
                    out.append("@media "+tail+" {"+imported+"}" if tail and tail.lower()!="all" else imported)
                    self.m["imports_inlined"]+=1
                except Exception as exc:
                    self.m["omissions"]["css_imports_missing"]+=1;self.m["resources"].append({"kind":"import","url":target,"error":str(exc)})
                continue
            out.append(tinycss2.serialize(self.walk([t],base)))
        return "".join(out)
    def sheet(self,url,stack=()):
        if url in self.css_cache:return self.css_cache[url]
        if time.monotonic()>self.deadline or self.sheet_count>=48:raise ValueError("CSS resource cap")
        self.sheet_count+=1
        raw,final,mime=fetch(url)
        if "css" not in mime.lower():raise ValueError("not CSS: "+mime)
        cleaned=self.css(raw.decode("utf-8","replace"),final,(*stack,url,final))
        self.m["resources"].append({"kind":"stylesheet","url":url,"final_url":final,"source_sha256":sha(raw),"source_bytes":len(raw),"inlined_sha256":sha(cleaned.encode())})
        self.css_cache[url]=cleaned
        return cleaned

def smoke(dst,m):
    colors=[("img",(31,183,57)),("bg",(135,40,171))]
    for label,color in colors:
        name="asset-smoke-"+label+".png";path=dst/name
        Image.new("RGB",(32,32),color).save(path)
        b=path.read_bytes();m["resources"].append(dict(kind="asset",file=name,sha256=sha(b),bytes=len(b),**raster(b,dst/(name+".bgra"))))
    b=b'<!DOCTYPE html><html><head><meta charset="utf-8"><style>html,body{margin:0;padding:0;background:white}#a{width:120px;height:80px;background:#2468ac}#b{width:100px;height:40px;background:#e08020}#bg{width:32px;height:32px;background-image:url(asset-smoke-bg.png);background-repeat:no-repeat}img{display:block}</style></head><body><div id="a"></div><div id="b"></div><img src="asset-smoke-img.png" width="32" height="32"><div id="bg"></div><p>R00b asset smoke</p></body></html>'
    (dst/"index.html").write_bytes(b);m.update(status="ready",html_bytes=len(b),sha256=sha(b));return m

def snapshot(spec,root):
    dst=root/spec["id"];dst.mkdir(parents=True,exist_ok=True)
    m=dict(spec,status="failed",captured_utc=datetime.now(timezone.utc).isoformat(),resources=[],imports_inlined=0,omissions={"html_active":0,"srcset":0,"inline_svg":0,"css_parse_errors":0,"css_imports_missing":0,"stylesheets_missing":0})
    if spec["kind"]=="synthetic":return smoke(dst,m)
    errors=[]
    for url in (spec["url"],spec.get("fallback")):
        if not url:continue
        try:
            raw,final,mime=fetch(url)
            if "html" not in mime.lower():raise ValueError("not HTML: "+mime)
            soup=BeautifulSoup(raw,"html.parser",from_encoding="utf-8")
            if spec["kind"]=="wiki" and not soup.select_one("#mw-content-text,main,.mw-parser-output"):raise ValueError("not Wikipedia article markup")
            if spec["kind"]=="zen" and not soup.select_one("#zen-intro,.intro"):raise ValueError("not Zen Garden markup")
            base=urljoin(final,soup.base.get("href","")) if soup.base else final
            m.update(final_url=final,source_bytes=len(raw),source_sha256=sha(raw),title_observed=soup.title.get_text(strip=True) if soup.title else "")
            cap=Capture(dst,m);om=m["omissions"]
            # Avoid touching descendants of a decomposed ancestor (R00 Wikipedia crash).
            for el in soup(["script","iframe","frame","embed","object","audio","video","base","noscript","source","svg"]):
                if el.parent is None or el.attrs is None:continue
                om["inline_svg" if el.name=="svg" else "html_active"]+=1;el.decompose()
            for el in soup.find_all("meta"):
                if el.attrs is None or el.parent is None:continue
                if el.get("http-equiv","").lower() in ("refresh","content-security-policy"):el.decompose()
            # Prefix trim BEFORE asset collection: no downloads for removed nodes.
            removed=0
            if len(str(soup).encode())>LIMIT:
                container=soup.select_one(".mw-parser-output") or soup.select_one("main") or soup.body
                if container:
                    for child in reversed(list(container.children)):
                        if len(str(soup).encode())<=LIMIT-8192:break
                        child.extract();removed+=1
            for el in soup.find_all(True):
                for attr in list(el.attrs):
                    low=attr.lower()
                    if low.startswith("on") or low in ("ping","poster","xlink:href"):del el[attr]
                    elif low=="srcset":
                        # 1x baseline: retain the actual src instead of responsive alternatives.
                        if not el.get("src") and el[attr]:
                            el["src"]=el[attr].strip().split()[0].rstrip(",")
                        del el[attr];om["srcset"]+=1
                    elif low in ("src","background"):
                        if el.name in ("img","input","body","table","td","th","tr") or low=="background":el[attr]=cap.asset(el[attr],base)
                        else:del el[attr]
                if el.has_attr("style"):el["style"]=cap.css(el["style"],base,decl=True)
                if el.name=="img":el.attrs.pop("loading",None)
            for el in soup.find_all("style"):
                el.string=cap.css(str(el.string) if el.string is not None else el.get_text(),base)
            count=0;total=0
            for link in list(soup.find_all("link")):
                # Wikipedia can contain malformed/nested body link tags.
                # Removing a parent link must not destroy descendants.
                if link.attrs is None or link.parent is None:continue
                for child in list(link.contents):link.insert_before(child.extract())
                rel=[str(v).lower() for v in link.get("rel",[])]
                if "stylesheet" not in rel or "alternate" in rel:link.decompose();continue
                href=urljoin(base,link.get("href",""))
                try:
                    if count>=32:raise ValueError("32-sheet cap")
                    cleaned=cap.sheet(href).encode()
                    if len(cleaned)>LIMIT or total+len(cleaned)>512*1024:raise ValueError("CSS byte cap")
                    name=f"sheet-{count:02}.css";(dst/name).write_bytes(cleaned)
                    m["resources"].append(dict(kind="replay-stylesheet",url=href,file=name,sha256=sha(cleaned),bytes=len(cleaned)))
                    total+=len(cleaned);count+=1;link["href"]=name
                    for attr in ("integrity","crossorigin","nonce"):link.attrs.pop(attr,None)
                except Exception as exc:
                    om["stylesheets_missing"]+=1;m["resources"].append(dict(kind="stylesheet",url=href,error=str(exc)));link.decompose()
            b=str(soup).encode()
            if len(b)>LIMIT:raise ValueError("HTML still exceeds worker cap: "+str(len(b)))
            if spec["kind"]=="zen" and count==0:raise ValueError("Zen Garden stylesheet missing")
            (dst/"index.html").write_bytes(b)
            m.update(status="ready",html_bytes=len(b),sha256=sha(b),trimmed_trailing_nodes=removed,linked_sheets=count,css_bytes=total)
            return m
        except Exception as exc:errors.append(f"{url}: {exc}");traceback.print_exc()
    m["errors"]=errors;return m

def main():
    ap=argparse.ArgumentParser();ap.add_argument("out",type=Path);ap.add_argument("--only",nargs="+");args=ap.parse_args()
    args.out.mkdir(parents=True,exist_ok=True);rows=[]
    for spec in json.loads((HERE/"corpus.json").read_text()):
        if args.only and spec["id"] not in args.only:continue
        print("R00B_SNAPSHOT",spec["id"],flush=True);m=snapshot(spec,args.out);rows.append(m)
        (args.out/spec["id"]/"manifest.json").write_text(json.dumps(m,indent=2));print(json.dumps(m,ensure_ascii=True),flush=True)
        time.sleep(.25)
    (args.out/"manifest.json").write_text(json.dumps(rows,indent=2))
if __name__=="__main__":main()
