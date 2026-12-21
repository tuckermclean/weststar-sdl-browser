from pathlib import Path
import importlib.util
p=Path(__file__).with_name("bitmap-import.py")
spec=importlib.util.spec_from_file_location("import_bitmap",p)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
bdf="""STARTFONT 2.1
PIXEL_SIZE 12
FONT_ASCENT 10
FONT_DESCENT 3
STARTCHAR space
ENCODING 32
DWIDTH 4 0
BBX 0 0 0 0
BITMAP
ENDCHAR
STARTCHAR A
ENCODING 65
DWIDTH 7 0
BBX 7 3 -1 -1
BITMAP
38
44
FE
ENDCHAR
STARTCHAR question
ENCODING 63
DWIDTH 6 0
BBX 5 2 0 0
BITMAP
F8
20
ENDCHAR
ENDFONT
"""
props,glyphs=m.parse_bdf(bdf)
assert props=={"PIXEL_SIZE":12,"FONT_ASCENT":10,"FONT_DESCENT":3}
assert glyphs[65]==(7,-1,-2,7,3,bytes.fromhex("3844FE"))
rows,data=m.encode(glyphs)
off,adv,x,y,w,h=rows[65-32]
assert (adv,x,y,w,h)==(448,-1,-2,7,3) and data[off:off+3]==bytes.fromhex("3844FE")
assert rows[0][4:]==(0,0)
print("M13_BITMAP_IMPORT_OK")
