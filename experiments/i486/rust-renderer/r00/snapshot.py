#!/usr/bin/env python3
"""Get real HTML + authored CSS. Produce a deliberately image-free local replay.
No live assets cached in repository; restricted graphics are not redistributed.
Snapshot artifacts are input evidence, not a republished website.
"""
import argparse, hashlib, json, re, time
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from datetime import datetime, timezone
import requests
from bs4 import BeautifulSoup
import tinycss2

HERE = Path(__file__).resolve().parent
LIMIT = 256 * 1024
CSS_TOTAL = 512 * 1024
MAX_DOWNLOAD = 4 * 1024 * 1024
UA = "Monolith-R00/0.1 (noncommercial browser compatibility testing; https://github.com/tuckermclean/weststar-sdl-browser)"
session = requests.Session()
session.headers.update({"User-Agent": UA, "Accept-Language":"en"})

def sha(b): return hashlib.sha256(b).hexdigest()

def fetch(url, maxbytes=MAX_DOWNLOAD):
    if urlsplit(url).scheme != "https":
        raise ValueError("HTTPS snapshots only: " + url)
    with session.get(url, timeout=(12,35), stream=True) as r:
        r.raise_for_status()
        if urlsplit(r.url).scheme != "https":
            raise ValueError("insecure redirect")
        data=bytearray()
        for chunk in r.iter_content(65536):
            data.extend(chunk)
            if len(data)>maxbytes: raise ValueError("response too large")
        return bytes(data),r.url,r.headers.get("Content-Type",""),r.headers.get("ETag"),r.headers.get("Last-Modified")

def css_clean(src, omissions, declaration=False):
    # Erase ALL url tokens, including nested functions; no images or remote
    # fonts, and no external imports in this first common-denominator replay.
    def walk(tokens):
        result=[]
        for t in tokens or []:
            if t.type=="at-rule" and t.lower_at_keyword=="import":
                omissions["css_imports"]+=1
                continue
            if t.type=="url" or (t.type=="function" and t.lower_name=="url"):
                omissions["css_urls"]+=1
                result.extend(tinycss2.parse_component_value_list('none'))
                continue
            if t.type=="comment":
                continue
            if t.type=="error":
                # Parse-error nodes cannot serialize as CSS. Preserve a
                # trace and omit only the malformed token.
                omissions["css_parse_errors"]+=1
                continue
            for attr in ("prelude","content","arguments","value"):
                v=getattr(t,attr,None)
                if isinstance(v,list): setattr(t,attr,walk(v))
            result.append(t)
        return result
    tokens = tinycss2.parse_component_value_list(src) if declaration else tinycss2.parse_stylesheet(src,skip_comments=False,skip_whitespace=False)
    return tinycss2.serialize(walk(tokens))

def snapshot(spec, root):
    dst=root/spec["id"]; dst.mkdir(parents=True,exist_ok=True)
    m=dict(spec,status="failed",captured_utc=datetime.now(timezone.utc).isoformat(),resources=[],omissions={"html_active":0,"html_images":0,"css_urls":0,"css_imports":0,"css_parse_errors":0,"stylesheets_missing":0})
    om=m["omissions"]
    if spec["kind"]=="synthetic":
        html='<!DOCTYPE html><html><head><meta charset="utf-8"><style>html,body{margin:0;padding:0;background:white}#a{width:120px;height:80px;background:#2468ac}#b{width:100px;height:40px;background:#e08020}</style></head><body><div id="a"></div><div id="b"></div><p>R00 geometry smoke</p></body></html>'
        b=html.encode(); (dst/"index.html").write_bytes(b)
        m.update(status="ready",html_bytes=len(b),sha256=sha(b))
        return m
    errors=[]
    for url in (spec["url"],spec.get("fallback")):
        if not url: continue
        try:
            raw, final, mime, etag, modified = fetch(url)
            if "html" not in mime.lower(): raise ValueError("not HTML: "+mime)
            soup=BeautifulSoup(raw,"html.parser",from_encoding="utf-8")
            if spec["kind"]=="wiki" and not soup.select_one("#mw-content-text,main,.mw-parser-output"):
                raise ValueError("not Wikipedia article markup")
            if spec["kind"]=="zen" and not soup.select_one("#zen-intro,.intro"):
                raise ValueError("not Zen Garden markup")
            if spec["kind"]=="other" and not soup.body: raise ValueError("not a page")
            base=urljoin(final,soup.base.get("href","")) if soup.base else final
            m.update(final_url=final,source_bytes=len(raw),source_sha256=sha(raw),etag=etag,last_modified=modified,title_observed=soup.title.get_text(strip=True) if soup.title else "")
            # Identify wiki revision from real HTML metadata, if present.
            rev=soup.find("meta",property="mw:revisionId")
            m["revision"]=rev.get("content") if rev else None
            for el in soup(["script","iframe","frame","embed","object","source","audio","video","base"]):
                el.decompose(); om["html_active"]+=1
            for el in soup.find_all("meta"):
                if el.get("http-equiv","").lower() in ("refresh","content-security-policy"): el.decompose()
            for el in soup.find_all(True):
                for attr in list(el.attrs):
                    low=attr.lower()
                    if low.startswith("on") or low in ("src","srcset","poster","background","ping","xlink:href"):
                        if low in ("src","srcset","poster","background"): om["html_images"]+=1
                        del el[attr]
                if el.name=="image": el.attrs.pop("href",None)
                if el.has_attr("style"): el["style"]=css_clean(el["style"],om,True)
            for el in soup.find_all("style"):
                content=el.get_text() if el.string is None else str(el.string)
                el.string=css_clean(content,om)
            total=0; count=0
            for link in list(soup.find_all("link")):
                rel=[str(v).lower() for v in link.get("rel",[])]
                if "stylesheet" not in rel or "alternate" in rel:
                    link.decompose(); continue
                href=urljoin(base,link.get("href",""))
                try:
                    if count>=32: raise ValueError("32-sheet cap")
                    css, dest, ctype, _, _=fetch(href,maxbytes=MAX_DOWNLOAD)
                    if "css" not in ctype.lower(): raise ValueError("not CSS: "+ctype)
                    cleaned=css_clean(css.decode("utf-8","replace"),om).encode()
                    if len(cleaned)>LIMIT or total+len(cleaned)>CSS_TOTAL: raise ValueError("CSS byte cap")
                    name=f"sheet-{count:02}.css"
                    (dst/name).write_bytes(cleaned)
                    m["resources"].append(dict(url=href,final_url=dest,file=name,source_sha256=sha(css),sha256=sha(cleaned),bytes=len(cleaned)))
                    total+=len(cleaned); count+=1; link["href"]=name
                    for attr in ("integrity","crossorigin","nonce"): link.attrs.pop(attr,None)
                except Exception as exc:
                    om["stylesheets_missing"]+=1
                    m["resources"].append(dict(url=href,error=str(exc)))
                    link.decompose()
            # Keep a real prefix of the page if it exceeds the existing
            # worker's cap. Remove whole trailing content blocks, not a
            # mid-tag byte cut. Mark all adaptations explicitly.
            b=str(soup).encode("utf-8")
            removed=0
            if len(b)>LIMIT:
                container=soup.select_one(".mw-parser-output") or soup.select_one("main") or soup.body
                if container:
                    for child in reversed(list(container.children)):
                        if len(b)<=LIMIT: break
                        child.extract(); removed+=1
                        b=str(soup).encode("utf-8")
            if len(b)>LIMIT: raise ValueError(f"HTML still exceeds 256KiB after prefix adaptation: {len(b)}")
            # Don't silently accept a Zen page without its actual design CSS.
            if spec["kind"]=="zen" and count==0:
                raise ValueError("Zen Garden design stylesheet was not captured")
            (dst/"index.html").write_bytes(b)
            m.update(status="ready",html_bytes=len(b),sha256=sha(b),trimmed_trailing_nodes=removed,linked_sheets=count,css_bytes=total)
            return m
        except Exception as exc:
            errors.append(f"{url}: {exc}")
    m["errors"]=errors
    return m

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("out",type=Path)
    ap.add_argument("--only",nargs="+")
    args=ap.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    rows=[]
    for spec in json.loads((HERE/"corpus.json").read_text()):
        if args.only and spec["id"] not in args.only: continue
        print("R00_SNAPSHOT",spec["id"],flush=True)
        m=snapshot(spec,args.out); rows.append(m)
        (args.out/spec["id"]/"manifest.json").write_text(json.dumps(m,indent=2))
        print(json.dumps(m,ensure_ascii=True),flush=True)
        time.sleep(.25)
    (args.out/"manifest.json").write_text(json.dumps(rows,indent=2))
if __name__=="__main__": main()
