import tempfile
import unittest
import json
from pathlib import Path
from score import analyze, complete, parse, parity, render, SCROLLS, VARIANT, CASES, TRIALS, PRIOR_BINARY, PRIOR_INIT, PRIOR_KERNEL, PRIOR_CONFIG, PRIOR_SOURCE


def log(ram=16):
    text = [f"M01_BOOT machine=i486 release=6.12.0 memtotal_kib={ram*1024-4096} available_kib={ram*1024-6000} swap_kib=0"]
    if ram == 128:
        text.append("M01_CALIBRATION ok=1")
    for case in CASES:
        text.append(f"M04_START case={case} variant={VARIANT} available_kib=2000")
        for i, scroll in enumerate(SCROLLS):
            text.append(f"M04_FRAME pid=17 frame={i} requested={scroll} scroll={min(scroll,19520)} doc_height=20000 "
                        "bytes=1152000 crc32=00000000 css=2 elapsed_ms=123 idle_rss_kib=1000 idle_anon_kib=500 "
                        "hwm_kib=1100 available_before_kib=400 available_idle_kib=300")
        text.append("M04B_WAIT minor_faults=100 major_faults=12 user_ms=100 sys_ms=23")
        text.append(f"M04_RESULT case={case} variant={VARIANT} pid=17 protocol=1 frames=9 expected_frames=9 rc=0 "
                    "signal=0 timeout=0 css=2 peak_rss_kib=1100 elapsed_ms=1107 available_before_kib=2000 available_after_kib=2100")
    text.append("M01_DONE")
    return "\n".join(text) + "\n"


class ScoreTest(unittest.TestCase):
    def test_complete_and_crc(self):
        g = parse(log())
        w = g["runs"][CASES[0]]
        self.assertTrue(complete(w, CASES[0]))
        self.assertEqual(parity(w, w), 9)
        new = parse(log().replace("crc32=00000000", "crc32=00000001"))["runs"][CASES[0]]
        self.assertEqual(parity(w, new), 0)
        self.assertFalse(complete(parse(log().replace("protocol=1", "protocol=0"))["runs"][CASES[0]], CASES[0]))

    def test_oom_is_not_harness_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "guest-8m-1.log").write_text(log(8).split("M04_FRAME")[0] + "Out of memory: Killed process 17\n")
            (out / "host-8m-1.json").write_text(json.dumps(dict(ram_mib=8, trial=1)))
            _, r, _ = analyze(out, 8, 1, parse(log(128)))
            self.assertEqual(r["outcome"], "OOM")
            self.assertIsNone(r["reclaim"]["pgscan_direct"])
            (out / "guest-8m-1.log").unlink()
            _, r, _ = analyze(out, 8, 1, parse(log(128)))
            self.assertEqual(r["outcome"], "harness error")

    def test_boot_timeout_is_observation(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "guest-8m-2.log").write_text("")
            (out / "host-8m-2.json").write_text(json.dumps(dict(ram_mib=8, trial=2, host_timeout=True)))
            _, r, _ = analyze(out, 8, 2, parse(log(128)))
            self.assertEqual(r["outcome"], "boot timeout")

    def test_floor_requires_two_passes_and_good_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            hashes = {"rootfs/binaries/weststar-compact": PRIOR_BINARY, "rootfs/init": PRIOR_INIT, "bzImage": PRIOR_KERNEL,
                      "results/kernel.config": PRIOR_CONFIG, "results/kernel-source.sha256": PRIOR_SOURCE,
                      "input1": "a", "input2": "b", "input3": "c"}
            (out / "hashes.json").write_text(json.dumps(hashes))
            for ram, trial in TRIALS:
                raw = log(ram)
                if ram == 8 or (ram == 10 and trial == 2):
                    raw = raw.split("M04_FRAME")[0] + "Out of memory: Killed process 17\n"
                (out / f"guest-{ram}m-{trial}.log").write_text(raw)
                (out / f"host-{ram}m-{trial}.json").write_text(json.dumps(dict(ram_mib=ram, trial=trial)))
            self.assertTrue(render(out))
            self.assertEqual(json.loads((out / "results.json").read_text())["floor_mib"], 12)
            (out / "guest-16m-2.log").write_text("Kernel panic\n")
            self.assertFalse(render(out))
            self.assertIsNone(json.loads((out / "results.json").read_text())["floor_mib"])

if __name__ == "__main__":
    unittest.main()
