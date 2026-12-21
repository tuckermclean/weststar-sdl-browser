"""Reproduce an offline-only inline SVG abort; verify both browser siblings."""
from pathlib import Path
import json
import subprocess
import sys
from PIL import Image

base,old,control,bitmap,out=map(lambda p:Path(p).resolve(),sys.argv[1:])
out.mkdir(parents=True,exist_ok=True)
fixtures=out/"fixtures";fixtures.mkdir(exist_ok=True)
(fixtures/"svg.html").write_text('''<!doctype html><html><body style="margin:0">
<div style="height:48px;background:#a32f71">Before SVG</div>
<svg width="64" height="40" viewBox="0 0 64 40"><rect width="64" height="40" fill="red"/></svg>
<div style="height:48px;background:#1465b2">After SVG, still readable</div></body></html>''')
(fixtures/"type.html").write_text('''<!doctype html><html><head><style>
body{margin:16px;color:#1f2328;background:white;font-family:sans-serif}
p{margin:8px 0} .serif{font-family:serif}.mono{font-family:monospace}
</style></head><body><h1>i486 document typography</h1>
<p style="font-size:12px">12px Helvetica: The quick brown fox jumps over the lazy dog.</p>
<p style="font-size:14px">14px Helvetica: The quick brown fox jumps over the lazy dog.</p>
<p style="font-size:16px">16px Helvetica: The quick brown fox jumps over the lazy dog.</p>
<p style="font-size:18px"><b>Bold</b> and <i>italic</i> and <b><i>bold italic</i></b> at 18px</p>
<p class="serif" style="font-size:16px">Times serif: abcdefghijklmnopqrstuvwxyz 0123456789</p>
<p class="serif" style="font-size:24px"><i>Č ć ž š đ — “quotes”</i></p>
<p class="mono">Monospace: 80486 / 66 MHz</p>
<p style="font-size:32px">Native bitmap heading</p>
</body></html>''')
def run(label,binary,*fixtures):
    dest=out/label;dest.mkdir(exist_ok=True)
    result=subprocess.run(["qemu-i386","-cpu","486",str(binary),"--m13-replay",str(dest),*[str(f) for f in fixtures]],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180)
    log=result.stdout.decode(errors="replace")
    (out/f"{label}.log").write_text(log)
    for f in dest.glob("*.ppm"):
        with Image.open(f) as im:im.save(f.with_suffix(".png"))
        f.unlink()
    return result.returncode,log,dest
old_rc,old_log,_=run("old-abort",old,fixtures/"svg.html")
assert old_rc!=0 and "offline layout: unsupported SVG" in old_log,(old_rc,old_log[-2000:])
report={"old_exit":old_rc}
for label,binary in (("control",control),("bitmap",bitmap)):
    rc,log,dest=run(label,binary,fixtures/"svg.html",fixtures/"type.html")
    assert rc==0,log[-3000:]
    assert "M13 UNSUPPORTED inline SVG" in log,log
    assert log.count("M13 FRAME ")==6,log
    with Image.open(dest/"0-0.png") as im:
        colors=im.convert("RGB").getcolors(800*480)
        assert sum(n for n,c in colors if c==(20,101,178))>5000
    report[label]={"exit":rc,"bytes":binary.stat().st_size}
assert (out/"control/1-0.png").read_bytes()!=(out/"bitmap/1-0.png").read_bytes(),"font candidate did not change specimen"
(out/"summary.json").write_text(json.dumps(report,indent=2)+"\n")
print("M13_FALLBACK_AND_BITMAP_OK",json.dumps(report))
