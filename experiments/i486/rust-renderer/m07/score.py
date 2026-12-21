"""Separate experimental observations from harness failure. Low RAM failure is data."""
import json
import re
import statistics
import sys
from pathlib import Path
from measure import CASES, RAMS, TRIALS, VARIANT

SCROLLS = (0, 480, 3600, 9000, 20000, 480, 0, 480, 0)
KEYS = ("frame", "requested", "scroll", "doc_height", "bytes", "crc32", "css")
PRIOR_BINARY = "884e8377926d3e6f336a32b27898e965bacf190fb5622e4fb3b33855f3ed1522"
PRIOR_INIT = "7feda5dec07e832376bf2609f77ac13f1c91bdeb1f6270d79852be925c9a0e3d"
PRIOR_KERNEL = "7deee73fd0753bc265f61da152a9f80bcc39549b6b9c6dde9d985d43d92cd946"
PRIOR_CONFIG = "e3fd85b6506b4f687defddeb16ffc8d55cc6a79ea7f83d84ddb0facbfc867b76"
PRIOR_SOURCE = "b6186df8b0adcd7514019670cf749f7e825aa9fddcf0867c2a890cce75c82316"
PRIOR_WIKI = "98ee4885375292d50eecefd73007ede98aca44f52fb0c54f8d8886d3f537aeeb"


def fields(s):
    return {k: int(v) if k != "crc32" and re.fullmatch(r"-?\d+", v) else v
            for k, v in re.findall(r"(\w+)=([^\s]+)", s)}


def parse(raw):
    d = dict(boot={}, calibration={}, done=False, runs={}, duplicates=False, oom=[], panic=[], host_errors=[])
    cur = None
    for line in raw.splitlines():
        tag, _, rest = line.partition(" ")
        x = fields(rest)
        if tag == "M01_BOOT":
            d["duplicates"] |= bool(d["boot"])
            d["boot"] = x
        elif tag == "M01_CALIBRATION":
            d["calibration"] = x
        elif tag == "M01_DONE":
            d["done"] = True
        elif tag == "M04_START":
            case = x.get("case")
            d["duplicates"] |= case in d["runs"] or cur is not None
            cur = dict(start=x, frames=[], vm=[], wait={}, result={}, oom=[])
            d["runs"][case] = cur
        elif tag == "M04_FRAME" and cur is not None:
            cur["frames"].append(x)
        elif tag == "M04B_VM" and cur is not None:
            cur["vm"].append(x)
        elif tag == "M04B_WAIT" and cur is not None:
            cur["wait"] = x
        elif tag == "M04_RESULT" and cur is not None:
            cur["result"] = x
            cur = None
        if any(s in line.lower() for s in ("out of memory", "oom-kill", "oom killer", "oom-killer")):
            d["oom"].append(line)
            if cur is not None:
                cur["oom"].append(line)
        if "kernel panic" in line.lower():
            d["panic"].append(line)
        if re.search(r"^qemu-system-i386: (?!terminating on signal)", line):
            d["host_errors"].append(line)
    return d


def complete(r, case):
    f, d = r.get("frames", []), r.get("result", {})
    if not (r.get("start", {}).get("variant") == d.get("variant") == VARIANT
            and d.get("case") == case and d.get("protocol") == 1
            and d.get("rc") == d.get("signal") == d.get("timeout") == 0
            and d.get("frames") == d.get("expected_frames") == len(f) == len(SCROLLS)
            and d.get("peak_rss_kib", 0) > 0 and not r.get("oom")):
        return False
    if len({x.get("doc_height") for x in f}) != 1 or len({x.get("css") for x in f}) != 1:
        return False
    return all(x.get("frame") == i and x.get("requested") == req
               and x.get("pid") == d.get("pid") and x.get("pid", 0) > 1
               and x.get("css") == d.get("css") and x.get("bytes") == 800 * 480 * 3
               and x.get("doc_height", 0) >= 480
               and x.get("scroll") == min(req, x["doc_height"] - 480)
               and x.get("elapsed_ms", -1) >= 0 and x.get("idle_rss_kib", 0) > 0
               and x.get("idle_anon_kib", -1) >= 0 and x.get("hwm_kib", 0) > 0
               and x.get("available_idle_kib", -1) >= 0
               and re.fullmatch(r"[0-9a-f]{8}", str(x.get("crc32", "")))
               for i, (req, x) in enumerate(zip(SCROLLS, f)))


def parity(r, ref):
    return sum(all(x.get(k) == y.get(k) for k in KEYS)
               for x, y in zip(r.get("frames", []), ref.get("frames", [])))


def analyze(res, ram, trial, reference=None):
    label = f"{ram}m-{trial}"
    p = res / f"guest-{label}.log"
    h = res / f"host-{label}.json"
    host = json.loads(h.read_text()) if h.is_file() else {}
    g = parse(p.read_text(errors="replace") if p.is_file() else "")
    b = g["boot"]
    valid_boot = (b.get("machine") == "i486" and b.get("release") == "6.12.0"
                  and b.get("swap_kib") == 0 and 0 < b.get("memtotal_kib", 0) <= ram * 1024
                  and 0 <= b.get("available_kib", -1) <= b["memtotal_kib"])
    ref = g if reference is None else reference
    wiki = g["runs"].get(CASES[0], {})
    blank = g["runs"].get(CASES[1], {})
    wcomplete = complete(wiki, CASES[0])
    wp = parity(wiki, ref["runs"].get(CASES[0], {}))
    bp = parity(blank, ref["runs"].get(CASES[1], {}))
    badhost = (not p.is_file() or not host or host.get("ram_mib") != ram or host.get("trial") != trial
               or host.get("host_error") or g["host_errors"] or g["duplicates"] or (b and not valid_boot)
               or (not b and not g["panic"] and not host.get("host_timeout") and not g["oom"]))
    clean = (valid_boot and g["done"] and not g["oom"] and not g["panic"] and wcomplete and wp == 9
             and complete(blank, CASES[1]) and bp == 9 and set(g["runs"]) == set(CASES))
    outcome = ("harness error" if badhost else "pass" if clean
               else "kernel panic" if g["panic"] else "OOM" if g["oom"]
               else "boot timeout" if not b else "guest timeout" if host.get("host_timeout") or wiki.get("result", {}).get("timeout")
               else "frame mismatch" if wcomplete and wp != 9 else "incomplete")
    frames = wiki.get("frames", [])
    available = [x["available_idle_kib"] for x in frames if x.get("available_idle_kib", -1) >= 0]
    times = [x["elapsed_ms"] for x in frames if x.get("elapsed_ms", -1) >= 0]
    start = wiki.get("start", {}).get("available_kib")
    mem = b.get("memtotal_kib")
    boot_avail = b.get("available_kib")
    faults = wiki.get("wait", {}).get("major_faults")
    vm = wiki.get("vm", [])
    deltas = {}
    for key in ("global_major_faults", "pgscan_direct", "pgsteal_direct", "allocstall"):
        vs = [x.get(key, -1) for x in vm]
        deltas[key] = vs[-1] - vs[0] if len(vs) >= 2 and min(vs) >= 0 and vs[-1] >= vs[0] else None
    peak_values = [x.get("hwm_kib", 0) for x in frames] + [wiki.get("result", {}).get("peak_rss_kib", 0)]
    metrics = dict(label=label, ram_mib=ram, trial=trial, outcome=outcome, memtotal_kib=mem,
                   reserved_kib=ram * 1024 - mem if mem else None,
                   boot_available_kib=boot_avail, boot_unavailable_kib=mem - boot_avail if valid_boot else None,
                   pre_wiki_available_kib=start, min_idle_available_kib=min(available, default=None),
                   frames=len(frames), crc_match=wp, blank_frames=len(blank.get("frames", [])), blank_crc_match=bp,
                   wiki_peak_rss_kib=max(peak_values) or None,
                   last_idle_anon_kib=frames[-1].get("idle_anon_kib") if frames else None,
                   first_frame_ms=times[0] if times else None,
                   median_scroll_ms=statistics.median(times[1:]) if len(times) > 1 else None,
                   major_faults=faults, reclaim=deltas, elapsed_ms=wiki.get("result", {}).get("elapsed_ms"),
                   warm_anon_drift_kib=frames[8]["idle_anon_kib"] - frames[6]["idle_anon_kib"] if wcomplete else None)
    return g, metrics, host


def render(res):
    ref, baseline, h = analyze(res, *TRIALS[0])
    rows = [baseline]
    hosts = [h]
    for ram, trial in TRIALS[1:]:
        _, row, host = analyze(res, ram, trial, ref)
        rows.append(row)
        hosts.append(host)
    hashes_path = res / "hashes.json"
    hashes = json.loads(hashes_path.read_text()) if hashes_path.is_file() else {}
    provenance = dict(compact_binary=hashes.get("rootfs/binaries/weststar-compact") == PRIOR_BINARY,
                      init=hashes.get("rootfs/init") == PRIOR_INIT, kernel=hashes.get("bzImage") == PRIOR_KERNEL,
                      kernel_config=hashes.get("results/kernel.config") == PRIOR_CONFIG,
                      kernel_source=hashes.get("results/kernel-source.sha256") == PRIOR_SOURCE,
                      wiki_html=hashes.get("rootfs/corpus/wikipedia-486/index.html") == PRIOR_WIKI)
    # Boots below 16 MiB are outcomes, not required passes. A broken reference,
    # host error or loss of the known-good 16 MiB control invalidates the experiment.
    control = baseline["outcome"] == "pass" and ref["calibration"].get("ok") == 1
    valid = (control and all(x["outcome"] == "pass" for x in rows if x["ram_mib"] == 16)
             and all(x["outcome"] != "harness error" for x in rows) and provenance["compact_binary"]
             and provenance["init"] and provenance["kernel_config"] and provenance["kernel_source"] and len(hashes) > 7)
    passes = [ram for ram in RAMS if all(x["outcome"] == "pass" for x in rows if x["ram_mib"] == ram)]
    floor = min(passes, default=None) if valid else None
    lines = ["# M07 — Physical RAM floor", "",
             "Unmodified M06 renderer and PID 1, same Linux 6.12 i486 configuration, no swap. "
             "128 MiB reference and two independent cold boots per target RAM; Wikipedia first, blank second. "
             "Matching CRCs require all nine frames and a clean controller result for both cases.", "",
             f"Prior M06 byte hashes: {provenance}. The kernel config and source hashes must match; kernel image may differ after a cache miss/rebuild. Wikipedia HTML match is informative only; all parity uses the current frozen corpus.", "",
             "| RAM / trial | Outcome | MemTotal KiB | Reserved KiB | Boot available KiB | Min idle available KiB | Wiki peak RSS KiB | CRCs / 9 | First ms | Median scroll ms | Major faults |",
             "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    def v(x): return "—" if x is None else str(x)
    for r in rows:
        keys = ("label", "outcome", "memtotal_kib", "reserved_kib", "boot_available_kib", "min_idle_available_kib",
                "wiki_peak_rss_kib", "crc_match", "first_frame_ms", "median_scroll_ms", "major_faults")
        lines.append("| " + " | ".join(v(r[k]) for k in keys) + " |")
    lines += ["", "| RAM / trial | Boot unavailable KiB | Pre-Wiki available KiB | Wiki idle anonymous KiB | Warm drift KiB | Wiki session ms | Blank CRCs / 9 |",
              "|---|---:|---:|---:|---:|---:|---:|"]
    for r in rows:
        keys = ("label", "boot_unavailable_kib", "pre_wiki_available_kib", "last_idle_anon_kib",
                "warm_anon_drift_kib", "elapsed_ms", "blank_crc_match")
        lines.append("| " + " | ".join(v(r[k]) for k in keys) + " |")
    lines += ["", f"Reference control: **{control}**. Measurement validity: **{valid}**.",
              f"Lowest tested RAM with 2/2 complete trials: **{floor if floor is not None else 'not established'}{' MiB' if floor is not None else ''}**.",
              "Reserved = configured RAM minus Linux MemTotal (includes firmware/reservations, not solely kernel). "
              "MemAvailable and process major faults are pressure proxies; the existing kernel has VM event counters disabled, "
              "so absent global reclaim values are null, not zero. Idle samples are not transient minima. "
              "Timing is emulated guest time including controller transfer/checksum; not a real 486 performance claim."]
    (res / "summary.md").write_text("\n".join(lines) + "\n")
    (res / "results.json").write_text(json.dumps(dict(valid=valid, floor_mib=floor, provenance=provenance, rows=rows, hosts=hosts), indent=2))
    print("\n".join(lines))
    return valid


if __name__ == "__main__":
    sys.exit(not render(Path(sys.argv[1]) / "results"))
