"""Recheck the archived DX2 measurements without a VM or third-party fixtures."""
import csv
import json
from pathlib import Path
import re
import subprocess
import sys

root = Path(__file__).resolve().parent
driver = root / "rust-renderer/m43"
evidence = driver / "evidence"
samples = root / "measurements"


def check(actual, expected, description):
    if actual != expected:
        raise SystemExit(f"{description}: got {actual!r}, expected {expected!r}")


def replay(path, rows):
    raw = path.read_bytes()
    parsed = subprocess.check_output([sys.executable, str(driver / "profile.py")], input=raw)
    if path.parent == evidence / "32":
        check(parsed == path.with_name("pages.jsonl").read_bytes(), True, "profile byte parity")
    events = [json.loads(line) for line in parsed.splitlines()]
    markers = [e["values"]["us"] for e in events
               if e["event"] in ("M18.FINAL_PRESENT_US", "M28.SCROLL_PRESENT")]
    check(len(markers), 9, path.name)
    for key, label in (("rss_kib", "VmRSS"), ("high_water_kib", "VmHWM"),
                       ("available_kib", "MemAvailable")):
        values = re.findall(label + r":\s+(\d+) kB", raw.decode(errors="replace"))
        check(list(map(int, values[-9:])), [int(r[key]) for r in rows], key)
    check(markers, [int(r["engine_us"]) for r in rows], "presentation times")
    first = next(e["values"]["us"] for e in events if e["event"] == "M18.FIRST_PRESENT_US")
    print(f"{path.name}  first band {first / 1e6:.3f}s  full {markers[0] / 1e6:.3f}s  "
          f"zoom {markers[5] / 1e6:.3f}s  peak {max(int(r['high_water_kib']) for r in rows)} KiB")


with (samples / "dx2-control.tsv").open() as table:
    data = list(csv.DictReader(table, delimiter="\t"))
check(len(data), 27, "action count")
for run, ram, path in [("rebuild", "32", evidence / "32/serial.log"),
                       ("checkout", "32", samples / "checkout-32.log"),
                       ("checkout", "64", samples / "checkout-64.log")]:
    trial = [r for r in data if r["run"] == run and r["ram_mib"] == ram]
    check([r["action"] for r in trial],
          "first down1 down2 down3 down4 zoom address link back".split(), path.name)
    replay(path, trial)


# Keep QEMU's guest clock and low-memory samples separate from the DX2 data.
sys.stdout.flush()
subprocess.run([sys.executable, str(root / "rust-renderer/m44/replay.py")], check=True)
