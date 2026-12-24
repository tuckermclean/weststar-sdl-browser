"""Check M44's archived QEMU observations without the build inputs or a VM."""
import csv
import hashlib
from pathlib import Path
import re

here = Path(__file__).resolve().parent
data = here / "evidence"


def check(actual, expected, label):
    if actual != expected:
        raise SystemExit(f"M44 {label}: got {actual!r}, expected {expected!r}")


def manifest(path):
    return {name: digest for digest, name in
            (line.split() for line in path.read_text().splitlines())}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_run(mode, ram):
    folder = data / mode / str(ram)
    text = (folder / "serial.log").read_text()
    label = f"{mode}/{ram}"

    def number(pattern):
        match = re.search(pattern, text)
        if not match:
            raise SystemExit(f"M44 {label}: missing {pattern}")
        return int(match[1])

    for marker in ("6.12.80-weststar16", "M44_INIT", "M44_BROWSER",
                   "M13 DOCUMENT file:///weststar/corpus/wikipedia-486/index.html",
                   "M44_END_SAMPLE"):
        check(marker in text, True, f"{label} {marker}")
    for error in ("Kernel panic", "Killed process", "M44_EXIT", "M44_VT_ERROR"):
        check(error in text, False, f"{label} {error}")
    check(number(r"MemTotal: (\d+) kB"), {16: 12028, 32: 28272}[ram], label)
    times = {}
    for name in ("html_and_sheets_us", "cascade_us", "layout_us",
                 "FIRST_PRESENT_US", "FINAL_PRESENT_US"):
        times[name] = number(r"\b" + name + r"[= ](\d+)")
    if mode == "plain":
        scrolls = [(int(y), int(us)) for y, us in
                   re.findall(r"M28 SCROLL_PRESENT y=(\d+) us=(\d+)", text) if int(y)]
        check([y for y, us in scrolls], [480, 960, 1440, 1920, 3681], label)
        for i, (y, us) in enumerate(scrolls, 1):
            times["zoom125" if y == 3681 else f"page_down_{i}"] = us
        pid = number(r"M44_PIDS weststar=(\d+)")
        highs = re.findall(r"Name: weststar\nVmHWM: (\d+) kB", text)
        available = re.findall(r"MemAvailable: (\d+) kB", text)
        faults = re.findall(rf"M44_FAULTS pid={pid} minor=\d+ major=(\d+)", text)
        observed = max(map(int, highs)), min(map(int, available)), int(faults[-1])
        check(observed, {16: (8108, 296, 39632), 32: (11220, 14756, 46)}[ram],
              f"{label} peak KiB, available KiB, major faults")
    else:
        check("Name: htop\n" in text, True, label)
        check("M44_STATS_READY" in text, ram == 16, label)
    print(f"M44 QEMU {label}  first band {times['FIRST_PRESENT_US']/1e6:.3f}s  "
          f"full {times['FINAL_PRESENT_US']/1e6:.3f}s")
    return [(mode, str(ram), key, str(value)) for key, value in times.items()]


def main():
    kernel = manifest(data / "kernel/SHA256SUMS")
    check(digest(data / "kernel/linux.config"), kernel["linux.config"], "config")
    browser = manifest(here.parent / "m43/evidence/files.sha256")["weststar"]
    rows = []
    for mode, path in (("plain", "plain/payload.sha256"), ("monitor", "monitor/stats.sha256")):
        ids = manifest(data / path)
        check(ids["cd/weststar"], browser, mode)
        check(ids["kernel/bzImage"], kernel["bzImage"], mode)
        for ram in (16, 32):
            rows.extend(read_run(mode, ram))
    with (data / "timings.csv").open(newline="") as stream:
        table = csv.reader(stream)
        check(next(table), ["disc", "MiB", "event", "guest_us"], "CSV header")
        check([tuple(row) for row in table], rows, "timings")

    frames = manifest(data / "frames.sha256")
    for ram in (16, 32):
        name = f"monitor/{ram}/wikipedia-htop.png"
        check(digest(data / name), frames[name], name)
    for frame in ("wikipedia", "down1", "down2", "down3", "down4", "zoom"):
        small, large = [f"plain/{ram}/{frame}.png" for ram in (16, 32)]
        for name in (small, large):
            check(digest(data / name), frames[name], name)
        check(frames[small], frames[large], f"{frame} across RAM sizes")
    print(f"M44 verified {len(rows)} guest timings and six matching frame pairs")


if __name__ == "__main__":
    main()
