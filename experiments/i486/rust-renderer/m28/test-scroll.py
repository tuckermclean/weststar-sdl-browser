"""Compare X11 pixel shifting against a full repaint at each scroll position."""

import argparse
import os
import re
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


def capture_scroll(binary, url, output, name, steps, full_redraw, interrupt=None, first_frame=None):
    log = output / f"{name}.log"
    env = os.environ.copy()
    for key in ("M14_FULL_REDRAW", "M18_DEFER_IMAGES", "M28_LEGACY_PRESENT"):
        env.pop(key, None)
    env["M15_PROFILE"] = "1"
    if interrupt == "image":
        env.pop("M25_EAGER_IMAGES", None)
        env["M30_EAGER_INTRINSIC"] = "1"
    else:
        env["M25_EAGER_IMAGES"] = "1"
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
            if interrupt is not None:
                start = log.stat().st_size
                cancelled_kind = "PAINT"

                def send(*arguments):
                    subprocess.run(["xdotool", *arguments], check=True)

                if interrupt == "scroll":
                    send("key", "Down")
                    started = "M29 PAINT_BEGIN y=60 "
                    interrupted, final = 60, 120
                elif interrupt == "after_band":
                    # The renderer must leave the old frame on the window while
                    # committing the next viewport would still expose gaps.
                    previous_frame = grab_document()
                    send("key", "Page_Down")
                    started = "M33 BAND_READY y=480 "
                    interrupted, final = 480, 540
                elif interrupt == "reverse":
                    send("key", "Down")
                    started = "M29 PAINT_BEGIN y=60 "
                    interrupted, final = 60, 0
                elif interrupt == "resize":
                    send("windowsize", window, "720", "450")
                    started = "M29 PAINT_BEGIN y=0 geometry=720x404"
                    interrupted, final = 0, 60
                elif interrupt == "reload":
                    send("key", "F5")
                    started = "M29 PAINT_BEGIN y=0 geometry=800x434"
                    interrupted, final = 0, 60
                elif interrupt == "image":
                    start = log.read_text().index("M18 FINAL_PRESENT_US")
                    started = "M13 IMAGE "
                    interrupted, final = 0, 60
                    cancelled_kind = "IMAGE"
                wait_for(process, log, lambda: started in log.read_text()[start:])
                if interrupt == "after_band":
                    in_progress = grab_document()
                    assert ImageChops.difference(previous_frame, in_progress).getbbox() is None
                send("key", "Up" if interrupt == "reverse" else "Down")
                wait_for(process, log, lambda: f"M28 SCROLL_PRESENT y={final} " in log.read_text()[start:])
                burst = log.read_text()[start:]
                cancelled = f"M29 {cancelled_kind}_INTERRUPTED y={interrupted}\n"
                if interrupt == "image":
                    # The key may land between decoding and repainting. In
                    # that case the scroll itself draws the new image.
                    before_scroll = burst.split(f"M29 PAINT_BEGIN y={final} ", 1)[0]
                    assert cancelled in burst or "M28 IMAGE_DAMAGE " not in before_scroll, burst
                else:
                    assert cancelled in burst, burst
                if interrupt == "scroll":
                    assert "M28 SCROLL_PRESENT y=60 " not in burst, burst
                if interrupt in ("scroll", "after_band"):
                    rows = re.search(rf"M14 SCROLL y={final} rows=(\d+)", burst)
                    assert rows and 0 < int(rows[1]) < 434, burst
                if interrupt == "image":
                    # Another deferred resource can finish after the scroll.
                    wait_for(process, log, lambda: not ImageChops.difference(first_frame, grab_document()).getbbox())
                return grab_document(), None
            frames = []
            shifts = []
            for key, position in steps:
                start = log.stat().st_size
                marker = f"M28 SCROLL_PRESENT y={position} "
                if key == "wheel-down":
                    subprocess.run(["xdotool", "mousemove", "420", "180", "click", "5"], check=True)
                else:
                    subprocess.run(["xdotool", "key", key], check=True)
                wait_for(process, log, lambda: marker in log.read_text()[start:])
                shifts.append(bool(re.search(rf"M33 FRAME y={position} upload_rows=\d+ shift=1 ",
                                             log.read_text()[start:])))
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
    steps = [("wheel-down", 60), ("Down", 120), ("Up", 60), ("Up", 0), ("Page_Down", 480), ("Down", 540), ("Up", 480), ("Down", 540)]
    url = args.wikipedia.as_uri()
    reference, full_shifts = capture_scroll(args.binary, url, args.output, "full", steps, True)
    candidate, shifts = capture_scroll(args.binary, url, args.output, "incremental", steps, False)
    assert not any(full_shifts), full_shifts
    assert shifts == [True, True, True, True, False, True, True, True], shifts
    trace = (args.output / "incremental.log").read_text()
    assert "M31 SCROLL_CACHE y=480 rows=60\n" in trace and "M14 SCROLL y=480 rows=0 " in trace, trace
    assert "M31 SCROLL_CACHE y=540 rows=60\n" in trace and "M14 SCROLL y=540 rows=0 " in trace, trace
    for (_, y), before, after in zip(steps, reference, candidate):
        difference = ImageChops.difference(before, after).getbbox()
        assert difference is None, (y, difference)

    burst_frame, _ = capture_scroll(args.binary, url, args.output, "burst", [], False, "scroll")
    assert ImageChops.difference(reference[1], burst_frame).getbbox() is None
    after_band, _ = capture_scroll(args.binary, url, args.output, "after-band", [],
                                   False, "after_band")
    assert ImageChops.difference(reference[5], after_band).getbbox() is None
    reversed_frame, _ = capture_scroll(args.binary, url, args.output, "reverse", [], False, "reverse")
    assert ImageChops.difference(reference[3], reversed_frame).getbbox() is None
    reloaded, _ = capture_scroll(args.binary, url, args.output, "reload", [], False, "reload")
    assert ImageChops.difference(reference[0], reloaded).getbbox() is None
    capture_scroll(args.binary, url, args.output, "resize", [], False, "resize")
    image_frame, _ = capture_scroll(args.binary, url, args.output, "image", [],
                                    False, "image", first_frame=reference[0])
    assert ImageChops.difference(reference[0], image_frame).getbbox() is None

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
    print("M33 PASS: stable frames, cached reverse scroll, pixel parity, fixed CSS fallback, and repaint interruption")


if __name__ == "__main__":
    main()
