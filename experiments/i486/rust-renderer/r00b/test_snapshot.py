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
    def test_smoke(self):
        with tempfile.TemporaryDirectory() as d:
            m=s.snapshot({"id":"smoke","kind":"synthetic"},Path(d))
            self.assertEqual(m["status"],"ready")
            self.assertEqual(len(m["resources"]),2)
if __name__=="__main__":unittest.main()
