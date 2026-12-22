"""Compare X11 pixel shifting against a full repaint at each scroll position."""

import argparse
import os
from pathlib import Path
import struct
import subprocess
import time

from PIL import Image, ImageChops


def wait_for(process, log, condition):
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline and process.poll() is None:
        if condition():
            return
        time.sleep(0.025)
    raise AssertionError(log.read_text())


def grab_document():
    data = subprocess.check_output(["xwd", "-root", "-silent"])
    header = struct.unpack_from(">25I", data)
    width, height = header[4:6]
    assert (header[3], header[7], header[11]) == (16, 0, 16), header
    assert header[14:17] == (0xF800, 0x07E0, 0x001F), header
    offset = header[0] + 12 * header[19]
    frame = Image.frombytes("RGB", (width, height), data[offset:],
                            "raw", "BGR;16", header[12], 1)
    return frame.crop((0, 28, 800, 462))


def capture_scroll(binary, url, output, name, steps, full_redraw):
    log = output / f"{name}.log"
    env = os.environ.copy()
    for key in ("M14_FULL_REDRAW", "M18_DEFER_IMAGES", "M28_LEGACY_PRESENT"):
        env.pop(key, None)
    env.update(M25_EAGER_IMAGES="1", M15_PROFILE="1")
    if full_redraw:
        env["M14_FULL_REDRAW"] = "1"
    with log.open("wb") as trace:
        process = subprocess.Popen(
            ["qemu-i386", "-cpu", "486", str(binary), "--x11", url],
            env=env, stdout=trace, stderr=trace,
        )
        try:
            wait_for(process, log, lambda: "M18 FINAL_PRESENT_US" in log.read_text())
            window = subprocess.check_output(
                ["xdotool", "search", "--name", "Stele / Weststar M13"], text=True
            ).strip()
            subprocess.run(["xdotool", "windowfocus", window], check=True)
            frames = []
            shifts = []
            for key, position in steps:
                start = log.stat().st_size
                marker = f"M28 SCROLL_PRESENT y={position} "
                subprocess.run(["xdotool", "key", key], check=True)
                wait_for(process, log, lambda: marker in log.read_text()[start:])
                shifts.append(f"M28 SCROLL_SHIFT y={position} " in log.read_text()[start:])
                frames.append(grab_document())
            return frames, shifts
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("binary", "wikipedia", "output"):
        parser.add_argument(name, type=lambda value: Path(value).resolve())
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    steps = [("Down", 60), ("Down", 120), ("Up", 60), ("Up", 0), ("Page_Down", 480)]
    url = args.wikipedia.as_uri()
    reference, full_shifts = capture_scroll(args.binary, url, args.output, "full", steps, True)
    candidate, shifts = capture_scroll(args.binary, url, args.output, "incremental", steps, False)
    assert not any(full_shifts), full_shifts
    assert shifts == [True, True, True, True, False], shifts
    for (_, y), before, after in zip(steps, reference, candidate):
        difference = ImageChops.difference(before, after).getbbox()
        assert difference is None, (y, difference)

    fixed = args.output / "fixed.html"
    fixed.write_text("""<!doctype html><style>
body { margin:0; height:1400px }
aside { position:fixed; top:10px; width:100px; height:30px; background:#c04020 }
main { margin-top:80px; height:200px; background:#2060a0 }
</style><aside>Fixed</aside><main>Scrolls</main>""")
    frames, fixed_shifts = capture_scroll(args.binary, fixed.as_uri(), args.output, "fixed",
                                         [("Down", 60)], False)
    assert fixed_shifts == [False], fixed_shifts
    assert frames[0].getpixel((90, 20))[0] > 160
    assert frames[0].getpixel((120, 95))[2] > 140
    print("M28 PASS: scrolling pixel parity, live X11 shift, and fixed CSS fallback")


if __name__ == "__main__":
    main()
