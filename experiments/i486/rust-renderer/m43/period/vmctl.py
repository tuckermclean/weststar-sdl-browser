import json
from pathlib import Path
import socket
import sys
import time

vm = sys.argv[1]
path = Path("/benchmark") / vm / "automation.sock"
deadline = time.monotonic() + 20
with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
    while True:
        try:
            conn.connect(str(path))
            break
        except (FileNotFoundError, ConnectionRefusedError):
            if time.monotonic() >= deadline:
                raise
            time.sleep(.15)
    conn.settimeout(180)
    with conn.makefile("rwb") as stream:
        for line in sys.stdin:
            command = line.rstrip("\n")
            if not command:
                continue
            serial = command.startswith("decoded ")
            if serial:
                command = "serial read 1 " + command[8:]
            if command.startswith("tty "):
                command = "serial write 1 " + (command[4:] + "\r").encode().hex()
            if command == "enter":
                command = "serial write 1 0d"
            stream.write((command + "\n").encode())
            stream.flush()
            reply = json.loads(stream.readline())
            if serial and reply.get("ok"):
                data = bytes.fromhex(reply.pop("data")).decode(errors="replace")
                print(data, flush=True)
            print(reply, flush=True)
