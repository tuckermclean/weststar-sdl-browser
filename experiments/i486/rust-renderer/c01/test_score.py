import unittest
from PIL import Image,ImageDraw
from score import evaluate
from generate import guarded

def canvas(color="white"):
    im=Image.new("RGB",(800,480),"white")
    if color!="white":ImageDraw.Draw(im).rectangle((0,0,99,59),fill=color)
    return im
class TestScore(unittest.TestCase):
    def test_geometry_requires_independent_pixels(self):
        c={"kind":"geometry"}
        self.assertEqual(evaluate(c,canvas("green"),canvas("green"),canvas("green"))["status"],"pass")
        self.assertEqual(evaluate(c,canvas(),canvas(),canvas("green"))["status"],"fail")
        r=evaluate(c,canvas("green"),canvas(),canvas("green"))
        self.assertEqual(r["status"],"pass");self.assertGreater(r["reference_oracle_changed_pixels"],0)
    def test_text_guard(self):
        c={"kind":"text","expectation":"match","min_ink":50}
        self.assertEqual(evaluate(c,canvas(),canvas())["status"],"reference-error")
        self.assertEqual(evaluate(c,canvas("green"),canvas("green"))["status"],"pass")
        self.assertEqual(evaluate(c,canvas("red"),canvas("green"))["status"],"fail")
        c["expectation"]="mismatch"
        self.assertEqual(evaluate(c,canvas("green"),canvas("green"))["status"],"fail")
        self.assertEqual(evaluate(c,canvas("red"),canvas("green"))["status"],"pass")
    def test_wpt_guard(self):
        c={"kind":"wpt","expectation":"match","min_green":2500}
        self.assertEqual(evaluate(c,canvas("blue"),canvas("blue"))["status"],"reference-error")
        self.assertEqual(evaluate(c,canvas("green"),canvas("green"))["status"],"pass")
    def test_no_scripts_or_remote_assets(self):
        for s in (b"<script></script>",b'<div onclick="x">',b'<link rel=stylesheet href="https://x">',b'<style>p{background:url(x)}</style>',b'<html class=reftest-wait>'):
            with self.subTest(s=s),self.assertRaises(ValueError):guarded(s,{})
        self.assertEqual(guarded(b'<link rel=match href=x.html>',{}),["x.html"])

if __name__=="__main__":unittest.main()
