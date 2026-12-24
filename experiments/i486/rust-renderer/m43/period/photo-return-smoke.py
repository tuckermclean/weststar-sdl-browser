import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time


ROOT = Path("/benchmark")
VM = ROOT / os.environ.get("WESTSTAR86_VM", "vm")
SOCKET = VM / "automation.sock"
EVIDENCE = ROOT / os.environ.get("WESTSTAR86_EVIDENCE", "evidence")
SCANCODES = dict(zip("1234567890-=", range(0x02, 0x0E)))
SCANCODES.update(zip("qwertyuiop", range(0x10, 0x1A)))
SCANCODES.update(zip("asdfghjkl", range(0x1E, 0x27)))
SCANCODES.update(zip("zxcvbnm", range(0x2C, 0x33)))
SCANCODES.update({"/": 0x35, " ": 0x39, "\n": 0x1C})
EVIDENCE.mkdir(exist_ok=True)


with (EVIDENCE / "emulator.log").open("wb") as log:
    process = subprocess.Popen(
        [
            str(ROOT / "emulator/src/86Box"), "-P", str(VM),
            "-R", str(ROOT / "roms"), "-N", "--automation", f"unix:{SOCKET}",
            "--automation-hold", "--automation-seed", "486",
        ],
        stdout=log, stderr=log,
        env=os.environ | {"SDL_AUDIODRIVER": "dummy"},
    )
    try:
        deadline = time.monotonic() + 25
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            while True:
                try:
                    sock.connect(str(SOCKET))
                    break
                except (FileNotFoundError, ConnectionRefusedError):
                    if process.poll() is not None or time.monotonic() > deadline:
                        raise
                    time.sleep(0.1)
            sock.settimeout(320)
            with sock.makefile("rwb") as stream:
                def call(command):
                    stream.write((command + "\n").encode())
                    stream.flush()
                    reply = json.loads(stream.readline())
                    if not reply.get("ok"):
                        raise RuntimeError((command, reply))
                    return reply

                if sys.argv[1:] == ["setup"]:
                    print(call("wait text 30000 DEL to enter SETUP"), flush=True)
                    call("key down 0x153")
                    call("step 350")
                    call("key up 0x153")
                    print(call(f"screenshot {EVIDENCE / 'setup.png'}"), flush=True)
                    for line in sys.stdin:
                        command = line.strip()
                        if not command:
                            continue
                        print(call(command), flush=True)
                        if command == "quit":
                            break
                    sys.exit(0)

                print("machine", call("info"), flush=True)
                call("step 12000")
                call("key down 0x3b")
                call("step 250")
                call("key up 0x3b")
                call("step 5000")
                print("post", call(f"screenshot {EVIDENCE / 'post-boot.png'}"), flush=True)
                if sys.argv[1:] == ["debug"]:
                    for line in sys.stdin:
                        command = line.strip()
                        if command:
                            print(call(command), flush=True)
                            if command == "quit":
                                break
                    sys.exit(0)
                call("key down 0x1c")
                call("step 125")
                call("key up 0x1c")
                boot = call("wait serial 155000 1 0 press Enter for a shell")
                print("boot", boot, flush=True)
                print(call(f"screenshot {EVIDENCE / 'boot.png'}"), flush=True)
                if boot.get("matched") and len(sys.argv) > 1:
                    def tty(command):
                        call(f"serial write 1 {(command + chr(13)).encode().hex()}")

                    case = os.environ.get("WESTSTAR86_CASE", "wikipedia-486")
                    tty("")
                    call("step 3500")
                    program = os.environ.get("WESTSTAR86_PROGRAM", "bench")
                    if program == "cold":
                        tty("fb=/sys/class/graphics/fb0; echo V:800x600p-60 >$fb/mode; echo 16 >$fb/bits_per_pixel; echo 800,600 >$fb/virtual_size")
                        tty("mkdir -p /tmp/.X11-unix; chmod 1777 /tmp/.X11-unix; Xfbdev :0 -fb /dev/fb0 -ac -nolisten tcp -fp /usr/share/fonts/terminus,built-ins >/tmp/cold-x.log 2>&1 &")
                        call("step 7000")
                        tty("echo COLD_READY >/dev/ttyS0; test -S /tmp/.X11-unix/X0 || cat /tmp/cold-x.log >/dev/ttyS0")
                        ready = call(f"wait serial 15000 1 {boot['next']} COLD_READY")
                        print("ready", ready, flush=True)
                        frames = EVIDENCE / "frames"
                        frames.mkdir(exist_ok=True)
                        call(f"record start 1000 {frames}")
                        tty('echo \'<!doctype html><style>body{margin:0;background:white;height:1500px}img{display:block;width:250px;height:187px;opacity:.7}</style><img src="file:///weststar/corpus/wikipedia-486/asset-80684619fe0c8410ba2a.jpg" width="250" height="187" alt="Processor"><p>Photo cache timing</p>\' >/tmp/photo-return.html')
                        tty("echo COLD_BEGIN >/dev/ttyS0; M15_PROFILE=1 DISPLAY=:0 /weststar/stele-weststar-tuned --x11 file:///tmp/photo-return.html >/dev/ttyS0 2>&1")
                        end = call(f"wait serial 145000 1 {ready['next']} M18 FIRST_PRESENT_US")
                        print("browser", end, flush=True)
                        if not end.get("matched"):
                            raise RuntimeError("Wikipedia did not paint")
                        call("record stop")
                        loaded = call(f"wait serial 25000 1 {end['next']} M28 IMAGE_DAMAGE rows=")
                        print("image settled", loaded, flush=True)
                        if not loaded.get("matched"):
                            raise RuntimeError("Photo did not paint")
                        pos = end["next"]
                        def press(code):
                            call(f"key down {code}")
                            call("step 60")
                            call(f"key up {code}")
                        frames = EVIDENCE / "return-frames"
                        frames.mkdir(exist_ok=True)
                        call(f"record start 100 {frames}")
                        call("step 400")
                        for name, code, y in (("down", "0x150", 60), ("up", "0x148", 0)):
                            print("key", name, y, call("info")["ms"], flush=True)
                            press(code)
                            finished = call(f"wait serial 12000 1 {pos} M28 SCROLL_PRESENT y={y}")
                            print("finished", name, finished, flush=True)
                            pos = finished["next"]
                            if not finished.get("matched"):
                                raise RuntimeError("Scroll did not settle")
                            call("step 500")
                        print("recorded", call("record stop"), flush=True)
                        print(call(f"screenshot {EVIDENCE / 'first.png'}"), flush=True)
                        data = call(f"serial read 1 {ready['next']}")
                        print(bytes.fromhex(data["data"]).decode(errors="replace"), flush=True)
                        call("quit")
                        sys.exit(0 if end.get("matched") else 1)
                    if program == "warm":
                        browser = sys.argv[1]
                        pages = os.environ.get("WESTSTAR86_PAGES", "simple wikipedia-486 zen-214 flex-grid").split()
                        tty(f"/weststar/warm {browser} {' '.join(pages)} >/tmp/warm.log 2>&1 &")
                        position = boot["next"]
                        for page in pages:
                            start = call(f"wait serial 175000 1 {position} WARM_BEGIN {browser} {page}")
                            print("warm", page, start, flush=True)
                            if not start.get("matched"):
                                data = call(f"serial read 1 {position}")
                                print(bytes.fromhex(data["data"]).decode(errors="replace"), flush=True)
                                call("quit")
                                sys.exit(1)
                            frames = EVIDENCE / f"{page}-frames"
                            frames.mkdir(exist_ok=True)
                            interval = int(os.environ.get("WESTSTAR86_INTERVAL", "500"))
                            call(f"record start {interval} {frames}")
                            end = call(f"wait serial 105000 1 {start['next']} WARM_END {browser} {page}")
                            print("end", page, end, flush=True)
                            print("recorded", call("record stop"), flush=True)
                            data = call(f"serial read 1 {position}")
                            print(bytes.fromhex(data["data"]).decode(errors="replace"), flush=True)
                            position = data["next"]
                            if not end.get("matched"):
                                call("quit")
                                sys.exit(1)
                        call("quit")
                        sys.exit(0)
                    if sys.argv[1] == "dillo" and program == "bench":
                        tty("export FONTCONFIG_FILE=/weststar/fonts.conf")
                        call("step 1100")
                    tty(f"/weststar/{program} {sys.argv[1]} {case} >/tmp/browser.log 2>&1 &")
                    start = call("wait serial 85000 1 0 WESTSTAR_BENCH_")
                    print("navigation", start, flush=True)
                    marker = call(f"serial read 1 {start.get('at', 0)}")
                    if not start.get("matched") or bytes.fromhex(marker["data"]).startswith(b"WESTSTAR_BENCH_FAILURE"):
                        call("step 850")
                        serial = call("serial read 1")
                        print(bytes.fromhex(serial["data"]).decode(errors="replace"), flush=True)
                        call("quit")
                        sys.exit(1)
                    frames = EVIDENCE / (sys.argv[1] + "-frames")
                    frames.mkdir(exist_ok=True)
                    interval = int(os.environ.get("WESTSTAR86_INTERVAL", "250"))
                    call(f"record start {interval} {frames}")
                    final_step = int(os.environ.get("WESTSTAR86_FINAL_STEP", "16000"))
                    for delta in (1000, 2000, 4000, 8000, 14000, final_step):
                        reply = call(f"step {delta}")
                        path = EVIDENCE / f"{sys.argv[1]}-{reply['ms']}.png"
                        print("frame", call(f"screenshot {path}"), flush=True)
                    print("recording", call("record stop"), flush=True)
                    if program == "compare":
                        reply = call(f"serial read 1 {start['next']}")
                        print(bytes.fromhex(reply["data"]).decode(errors="replace"), flush=True)
                        call("quit")
                        sys.exit(0)
                    position = call("serial read 1")["next"]
                    tty("ps -eo pid,stat,wchan:22,args | tail -14; tail -35 /tmp/browser.log; dmesg | tail -10")
                    call("step 3000")
                    reply = call(f"serial read 1 {position}")
                    print(bytes.fromhex(reply["data"]).decode(errors="replace"), flush=True)
                call("quit")
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
