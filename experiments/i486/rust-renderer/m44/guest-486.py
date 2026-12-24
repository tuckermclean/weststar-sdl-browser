"""Use the M43 held-clock setup. M44 boots straight to the local article."""
from pathlib import Path
from runpy import run_path

driver = run_path(str(Path(__file__).resolve().parents[1] / "m35" / "benchmark-86box.py"))

def check(e, unused, evidence):
    print("Machine", e.call("info"), flush=True)
    e.call("step 12000")
    e.screen(evidence / "post.png")
    e.key("0x3b")  # M43's empty floppy warning
    e.call("step 5180")
    e.key("0x1c")
    pos = 0

    def until(event, name, timeout=160000, delay=0):
        nonlocal pos
        begin = pos
        result = e.wait(event, pos, timeout)
        pos = result["next"]
        if delay:
            e.call(f"step {delay}")
        e.screen(evidence / (name + ".png"))
        print("M44", name, result, e.trace(begin), flush=True)

    try:
        until("M44_INIT", "linux")
        until("M44_BROWSER", "x11")
        until("M18 FINAL_PRESENT_US", "initial")
        until("250x187", "photo-decode")
        until("M44_SAMPLE", "wikipedia", delay=6000)
        for i in range(1, 5):
            e.key("0x151")
            until(f"M28 SCROLL_PRESENT y={480*i} ", f"down{i}", delay=800)
        e.call("key down 0x1d 0x2a")
        e.key("0x0d")
        e.call("key up 0x2a 0x1d")
        until("M28 SCROLL_PRESENT", "zoom", delay=800)
        until("VmHWM:", "last", delay=1000)
        print("M44_OK", flush=True)
    finally:
        e.screen(evidence / "end.png")
        print(e.trace(pos), flush=True)
        e.call("quit")

if __name__ == "__main__":
    driver["main"](check)
