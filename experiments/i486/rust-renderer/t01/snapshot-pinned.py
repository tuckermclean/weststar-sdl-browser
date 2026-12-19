#!/usr/bin/env python3
"""T01 capture: actual Zen Garden designs from the project's pinned source tree.

Only the source acquisition changes. Identical replay bytes continue to feed
Firefox, Stele and both Weststar variants via the R00b snapshot pipeline.
"""
import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import unquote, urlsplit

UPSTREAM = "https://github.com/mezzoblue/csszengarden.com"
REVISION = "bc4c959ac50af769ca188a5f55a8466eb1a333f5"
ZEN_HOSTS = {"csszengarden.com", "www.csszengarden.com"}
DESIGNS = {"001", "213", "214", "215", "216", "217", "218", "219", "220", "221"}
STATIC_MIME = {
    ".css": "text/css", ".png": "image/png", ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg", ".gif": "image/gif", ".svg": "image/svg+xml",
    ".webp": "image/webp", ".avif": "image/avif", ".ico": "image/x-icon",
    ".bmp": "image/bmp", ".woff": "font/woff", ".woff2": "font/woff2",
    ".ttf": "font/ttf", ".otf": "font/otf",
    ".eot": "application/vnd.ms-fontobject",
}


class ZenSource:
    def __init__(self, root, network_fetch):
        self.root = Path(root).resolve()
        self.network_fetch = network_fetch
        revision = subprocess.check_output(
            ["git", "-C", str(self.root), "rev-parse", "HEAD"], text=True
        ).strip()
        if revision != REVISION:
            raise ValueError(f"unexpected Zen Garden source revision: {revision}")

    def page(self, design, limit):
        # Match the site's own .htaccess numeric-design route. No PHP web
        # server, request-controlled PHP, remote includes or network URLs.
        if design not in DESIGNS:
            raise ValueError("Zen Garden design not in corpus")
        php = (
            '$_SERVER["DOCUMENT_ROOT"]=$argv[1];'
            '$_GET["css"]=$argv[2];$lang="";'
            'require $argv[1]."/index.php";'
        )
        result = subprocess.run(
            ["php", "-d", "allow_url_fopen=0", "-d", "allow_url_include=0",
             "-d", f"open_basedir={self.root}", "-d", "display_errors=stderr",
             "-d", "disable_functions=exec,passthru,shell_exec,system,proc_open,popen",
             "-r", php, str(self.root), design],
            cwd=self.root, env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},
            capture_output=True, check=True, timeout=15
        )
        raw = result.stdout
        if len(raw) > limit:
            raise ValueError("Zen HTML exceeds download cap")
        if b'id="zen-intro"' not in raw or f'/{design}/{design}.css'.encode() not in raw:
            raise ValueError("upstream did not generate the requested Zen design")
        return raw

    def fetch(self, url, limit=4*1024*1024):
        u = urlsplit(url)
        if u.hostname not in ZEN_HOSTS:
            return self.network_fetch(url, limit)
        if (u.scheme not in ("http", "https") or u.username or u.password
                or u.port not in (None, 80, 443)):
            raise ValueError("invalid Zen origin")
        path = unquote(u.path)
        design = re.fullmatch(r"/([0-9]{3})/?", path)
        if design:
            return self.page(design[1], limit), url, "text/html; charset=utf-8"
        # Only static CSS/image/font files are served. Resolve before reading
        # to prevent traversal and symlink escapes.
        target = (self.root / path.lstrip("/")).resolve()
        if not target.is_relative_to(self.root):
            raise ValueError("Zen asset path outside source tree")
        mime = STATIC_MIME.get(target.suffix.lower())
        if not mime:
            raise ValueError("unsupported Zen asset extension")
        if not target.is_file() or target.stat().st_size > limit:
            raise ValueError("missing or oversized Zen source asset: " + path)
        return target.read_bytes(), url, mime


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("zen_source", type=Path)
    parser.add_argument("--only", nargs="+")
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "r00b"))
    # Also support the local test checkout with sibling t01/ and r00b/.
    import snapshot as replay
    source = ZenSource(args.zen_source, replay.fetch)
    replay.fetch = source.fetch
    args.out.mkdir(parents=True, exist_ok=True)
    rows = []
    for spec in json.loads((replay.HERE / "corpus.json").read_text()):
        if args.only and spec["id"] not in args.only:
            continue
        spec = dict(spec)
        if spec["kind"] == "zen":
            spec.update(source_mode="official repository PHP replay",
                        source_repository=UPSTREAM, source_revision=REVISION,
                        source_note="Original upstream design and assets; logical site URLs resolve to pinned local files. External fonts remain subject to normal capture policy.")
        print("T01_SNAPSHOT", spec["id"], flush=True)
        m = replay.snapshot(spec, args.out)
        rows.append(m)
        (args.out / spec["id"] / "manifest.json").write_text(json.dumps(m, indent=2))
        print(json.dumps(m, ensure_ascii=True), flush=True)
        time.sleep(.25)
    (args.out / "manifest.json").write_text(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
