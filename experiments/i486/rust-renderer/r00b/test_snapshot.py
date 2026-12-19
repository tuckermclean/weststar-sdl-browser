"""Network-free fixture checks before running the live collector."""
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import snapshot as s
class CaptureTest(unittest.TestCase):
    def test_import_and_image_and_nested_decompose(self):
        buf=io.BytesIO();Image.new("RGBA",(2,2),(30,60,90,128)).save(buf,format="PNG")
        files={
            "https://csszengarden.com/demo/":(b'<html><head><link rel="stylesheet" href="style.css"></head><body><div id="zen-intro"><object><svg><image href="outside"/></svg></object><img src="p.png"></div></body></html>',"text/html"),
            "https://csszengarden.com/demo/style.css":(b'@import "sub/import.css" screen; body{background:url(p.png)}',"text/css"),
            "https://csszengarden.com/demo/sub/import.css":(b'.intro{background-image:url(../p.png)}',"text/css"),
            "https://csszengarden.com/demo/p.png":(buf.getvalue(),"image/png"),
        }
        def fetch(u,*args):
            b,m=files[u];return b,u,m
        with tempfile.TemporaryDirectory() as d,patch.object(s,"fetch",fetch):
            root=Path(d);m=s.snapshot({"id":"test","kind":"zen","url":"https://csszengarden.com/demo/"},root)
            self.assertEqual(m["status"],"ready",m)
            self.assertEqual(m["imports_inlined"],1)
            images=[r for r in m["resources"] if r.get("native_raster")]
            self.assertEqual(len(images),1)
            p=root/"test";name=images[0]["file"]
            self.assertIn(name,(p/"index.html").read_text())
            self.assertIn(name,(p/"sheet-00.css").read_text())
            self.assertNotIn("@import",(p/"sheet-00.css").read_text())
            self.assertEqual((p/(name+".bgra")).read_bytes()[8:12],bytes([45,30,15,128]))
    def test_nested_wikipedia_link_preserved(self):
        html=b'<html><head></head><body><main class="mw-parser-output"><p>Article</p></main></body></html>'
        original=s.BeautifulSoup
        def parse(*a,**kw):
            soup=original(*a,**kw)
            outer=soup.new_tag("link",attrs={"rel":"mw:PageProp"})
            inner=soup.new_tag("link",attrs={"rel":"stylesheet","href":"style.css"})
            outer.append(inner)
            outer.append(soup.new_tag("span"))
            soup.head.append(outer)
            return soup
        def fetch(url,*a):
            if url.endswith("style.css"):return b'body{color:green}',url,"text/css"
            return html,url,"text/html"
        with tempfile.TemporaryDirectory() as d,patch.object(s,"fetch",fetch),patch.object(s,"BeautifulSoup",parse):
            root=Path(d);m=s.snapshot({"id":"wiki","kind":"wiki","url":"https://en.wikipedia.org/wiki/Test"},root)
            self.assertEqual(m["status"],"ready",m)
            self.assertEqual(m["linked_sheets"],1)
            self.assertIn("sheet-00.css",(root/"wiki/index.html").read_text())
    def test_smoke(self):
        with tempfile.TemporaryDirectory() as d:
            m=s.snapshot({"id":"smoke","kind":"synthetic"},Path(d))
            self.assertEqual(m["status"],"ready")
            self.assertEqual(len(m["resources"]),2)
if __name__=="__main__":unittest.main()
