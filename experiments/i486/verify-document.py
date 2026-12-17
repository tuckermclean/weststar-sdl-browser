#!/usr/bin/env python3
"""Independent fixed-coordinate W06 pixel oracle; no engine geometry input."""
from pathlib import Path
import sys

path = Path(sys.argv[1] if len(sys.argv) > 1 else "out/document.ppm")
magic, dims, maxval, data = path.read_bytes().split(b"\n", 3)
assert magic == b"P6" and dims == b"320 160" and maxval == b"255"
w, h = map(int, dims.split())
assert len(data) == w * h * 3
def pixel(x, y):
    i = (y*w+x)*3
    return data[i:i+3].hex()
def check(x, y, color, label):
    actual = pixel(x, y)
    print(f"{label}: ({x},{y}) actual={actual} expected={color}", flush=True)
    assert actual == color, label

# These positions are derived from the fixture CSS, not from Weststar's box dump.
# panel border box 212x44; flex 24px tall; grid 24px tall; table begins at y=92.
for x,y,color,label in [
    (0,0,"123456","panel border top left"),
    (211,43,"123456","panel border bottom right"),
    (205,20,"dceeff","panel background"),
    (215,20,"ffffff","outside panel"),
    (10,50,"d03030","flex first"),
    (55,50,"ffffff","flex gap"),
    (65,50,"208040","flex second"),
    (115,50,"ffffff","outside flex items"),
    (10,75,"2040c0","grid first"),
    (44,75,"ffffff","grid gap"),
    (55,75,"e0c020","grid second"),
    (112,75,"ffffff","outside grid items"),
    (10,100,"8030a0","table first cell"),
    (70,100,"208080","table second cell"),
    (130,100,"ffffff","outside table"),
    (319,159,"ffffff","canvas background"),
]:
    check(x,y,color,label)

# Independently recorded upstream bitmap rows for A (regular) and R (bold).
# Require both exact glyphs, adjacent, on the first line. Search a small
# window for text origin rather than deriving it from the renderer's boxes.
A=[0,0,0x3c,0x42,0x42,0x42,0x42,0x7e,0x42,0x42,0x42,0x42,0,0,0,0]
R=[0,0,0xfc,0xc6,0xc6,0xc6,0xc6,0xfc,0xf0,0xd8,0xcc,0xc6,0,0,0,0]
def glyph(x,y,rows):
    return all(pixel(x+c,y+r)==("000000" if bits & (0x80>>c) else "dceeff")
               for r,bits in enumerate(rows) for c in range(8))
matches=[(x,y) for x in range(4,11) for y in range(4,13) if glyph(x,y,A) and glyph(x+8,y,R)]
print("adjacent regular A / bold R golden matches:",matches,flush=True)
assert matches, "native painter did not draw expected regular/bold text"
assert any(pixel(x,y)=="000000" for y in range(22,38) for x in range(6,150)), "second line missing"
print("PASS W06 native HTML/CSS paint: canvas, border, background, flex, grid, table, golden text")
