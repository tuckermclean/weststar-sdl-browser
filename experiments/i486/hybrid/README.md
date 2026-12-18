# H01 — Stele browser shell / Weststar document engine

An isolated experiment on this fork, **not a change to Stele main or a release**.
Pinned Stele b6c7f8bbe3553d831e42b978259e194244d9fa2a; Weststar W07e2 59e801d67bda0acd9e0f6e8939d333f5b74a8360.
Both GPL-3.0-or-later. Stele's chrome, address editor, history, event classifier,
URL resolver, HTTP/HTTPS/file/data fetch dispatcher, surface, PNG writer and
Protolith backend are reused; copied classifier/resolver code is from the cited
Stele revision. Weststar retains the W07e2 optimized CSS ABI and one-shot
lifetime, Lexbor, bitmap text and native paint. No SDL, JS runtime, HarfBuzz,
FreeType or fontconfig. No additional Rust dependency.

## Protocol and use

Unzip the CI artifact, set both binaries executable and kept side-by-side:

    ./stele-weststar ./index.html
    ./stele-weststar --trusted-network http://127.0.0.1:8000/page.html
    ./stele-weststar --capture ./index.html window.png
    ./stele-weststar --render-fb ./index.html

The GUI is genuine Stele chrome through its existing Protolith X11 path.
The fb mode is a one-shot presentation, not a tested interactive session.
The UI controller delegates document rendering and actual link hit queries to
one Weststar child per layout/scroll/hit. Stele's fetch dispatcher supplies
main documents and linked CSS on demand to the child via bounded pipes.
On resize/scroll/hit the raw document and previously fetched sheets are
reused, not re-fetched. Relative links use the final response URL.
The worker can be located via STELE_WESTSTAR_WORKER; for CI use
STELE_WESTSTAR_QEMU=/usr/bin/qemu-i386.

Safety/scope: trusted documents only; not a security sandbox or production
browser. Remote fetch requires explicit --trusted-network (including loopback).
Stele's HTTPS still needs its existing OpenSSL executable. No JavaScript is
linked. No duplicate Stele DOM or layout is intended to run. In this spike
external CSS is bounded to 32 sheets / 512 KiB total, @import sheets are
omitted, documents <=256 KiB, viewport <=800x600. Images, backgrounds requiring
image decoding, object fallback, forms, fragment navigation and iframe support
are not integrated. Unsupported Weststar paths can abort the worker; chrome
reports errors rather than pretending to render. No guarantee of a full 16 MiB
interactive session until measured in a full-system guest.

Two static executables deliberately violate Stele's single-binary release
contract; combined size is recorded, no release-size or memory claim.
Next evaluate a C ABI and static link, shared surface, resource/decode callback,
and retained layout/hit state. Measure before choosing. The intent is to retain
Protolith rather than introducing SDL and a redundant UI. Existing Stele
acceptance/goldens are untouched.
