"""Boot the finished optical disc, observe X11 over serial and save real VGA frames."""
import json, os, socket, subprocess, sys, time
from pathlib import Path
from PIL import Image

out = Path("out").resolve()
ram = int(sys.argv[1])
assert ram in (16, 32)
work = out / "evidence" / str(ram)
work.mkdir()
os.chdir(work)
cmd = ["qemu-system-i386", "-machine","pc,accel=tcg","-cpu","486","-m",str(ram),
       "-boot","d","-cdrom",str(out/"weststar-16m.iso"),"-nic","none","-vga","std",
       "-display","none","-no-reboot","-serial","file:serial.log",
       "-qmp","unix:control,server=on,wait=off"]
print(cmd, flush=True)
proc = subprocess.Popen(cmd)
sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
sock.settimeout(12)

def call(action, **args):
    conn.write((json.dumps(dict(execute=action, arguments=args))+'\n').encode())
    while True:
        line = conn.readline()
        if not line:
            raise RuntimeError("QEMU disconnected")
        reply = json.loads(line)
        if "error" in reply:
            raise RuntimeError(reply)
        if "return" in reply:
            return reply["return"]

def screen(label):
    call('screendump', filename=str(work/'vga.ppm'))
    with Image.open('vga.ppm') as im:
        im.save(label+'.png')
    Path('vga.ppm').unlink()

def log():
    return Path("serial.log").read_text(errors="replace")

def wait(marker, after=0, seconds=75):
    until = time.monotonic()+seconds
    while time.monotonic() < until:
        s = log()[after:]
        if proc.poll() is not None or any(x in s for x in
              ('Kernel panic', 'M44_EXIT','Killed process','Out of memory:')):
            break
        if marker in s:
            print(marker,flush=True)
            return
        time.sleep(.25)
    raise RuntimeError('did not reach '+marker)

try:
    for _ in range(100):
        if Path("control").exists():
            break
        time.sleep(.1)
    sock.connect("control")
    conn = sock.makefile('rwb', buffering=0)
    assert 'QMP' in json.loads(conn.readline())
    call('qmp_capabilities')
    wait("M44_INIT")
    wait("M44_BROWSER")
    wait("M18 FINAL_PRESENT_US")
    screen("initial")
    wait("250x187")
    time.sleep(8)
    screen("wikipedia")
    with Image.open("wikipedia.png") as view:
        assert view.size == (800,600)
        assert len(set(view.crop((525,325,770,445)).getdata())) > 100
    wait("VmHWM:")
    for i, key in enumerate(["pgdn"]*4+["ctrl-shift-equal"],1):
        pos = len(log())
        call("human-monitor-command", **{"command-line":"sendkey "+key})
        wait("M28 SCROLL_PRESENT y="+(str(480*i)+" " if i<=4 else ""),pos,40)
        time.sleep(.4)
        screen("down"+str(i) if i<=4 else "zoom")
    wait("M44_END_SAMPLE",len(log()),25)
    assert "MemAvailable:" in log() and "M44_FAULTS" in log()
    assert "unrecognized option" not in log() and "Usage: " not in log()
    assert "M28 SCROLL_PRESENT y=3681 " in log()
    assert "M13 DOCUMENT file:///weststar/corpus/wikipedia-486/index.html" in log()
    assert "M44_EXIT" not in log()
    print(f"PASS {ram} MiB")
finally:
    if proc.poll() is None:
        try:
            screen("last")
        finally:
            proc.terminate()
            proc.wait(timeout=10)
    sock.close()
    if Path("control").exists():
        Path("control").unlink()
    if Path("serial.log").exists():
        print(log()[-2600:])
