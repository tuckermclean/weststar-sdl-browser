"""Run the cold SVG and warm zoom/scroll comparisons on a booted benchmark CD.

The automation-enabled 86Box source tree, ROMs, VM config and disc must
be available under the supplied benchmark directory. The VM config selects
the Shuttle HOT-433A, DX2-66, 64 MiB and S3 Trio64V2/DX in 16-bit fbdev.
"""
import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import time


class Emulator:
    def __init__(self, stream):
        self.stream = stream

    def call(self, command):
        self.stream.write((command + '\n').encode())
        self.stream.flush()
        reply = json.loads(self.stream.readline())
        if not reply['ok']:
            raise RuntimeError((command, reply))
        return reply

    def tty(self, command):
        return self.call(f'serial write 1 {(command + chr(13)).encode().hex()}')

    def trace(self, after):
        data = self.call(f'serial read 1 {after}')
        return bytes.fromhex(data['data']).decode(errors='replace').replace('\0', '')

    def wait(self, marker, after, timeout=100000):
        result = self.call(f'wait serial {timeout} 1 {after} {marker}')
        if not result['matched']:
            print(self.trace(after), flush=True)
            raise RuntimeError((marker, result))
        return result

    def marker(self, suffix, after):
        return self.wait('M35_BENCH_' + suffix, after)

    def key(self, key):
        down = self.call(f'key down {key}')
        self.call('step 80')
        self.call(f'key up {key}')
        return down

    def record(self, directory):
        directory.mkdir(exist_ok=True)
        self.call(f'record start 250 {directory}')

    def screen(self, path):
        self.call(f'screenshot {path}')


def benchmark(emulator, binary, evidence):
    e = emulator
    print('Machine', e.call('info'), flush=True)
    e.call('step 12000')
    e.key('0x3b')
    e.call('step 5180')
    e.key('0x1c')
    boot = e.wait('press Enter for a shell', 0, 155000)
    e.tty('')
    e.call('step 3500')
    e.tty('fb=/sys/class/graphics/fb0; echo V:800x600p-60 >$fb/mode; '
          'echo 16 >$fb/bits_per_pixel; echo 800,600 >$fb/virtual_size')
    e.tty('mkdir -p /tmp/.X11-unix; chmod 1777 /tmp/.X11-unix; '
          'Xfbdev :0 -fb /dev/fb0 -ac -nolisten tcp '
          '-fp /usr/share/fonts/terminus,built-ins >/tmp/m35-x.log 2>&1 &')
    e.call('step 7000')
    e.tty("printf 'M35_BENCH_%s\\n' READY >/dev/ttyS0; export DISPLAY=:0")
    ready = e.marker('READY', boot['next'])
    pos = ready['next']
    launch = (f'M15_PROFILE=1 M25_EAGER_IMAGES=1 M35_SVG_PROFILE=1 {binary} --x11 ')
    wiki = 'file:///weststar/corpus/wikipedia-486/index.html'
    e.tty(f'{launch}{wiki} >/dev/ttyS0 2>&1 &')
    first = e.wait('M18 FINAL_PRESENT_US', pos)
    e.call('step 350')
    e.screen(evidence / 'wiki-100.png')
    e.record(evidence / 'zoom')
    e.call('key down 0x1d 0x2a')
    key = e.key('0x0d')
    e.call('key up 0x2a 0x1d')
    zoom = e.wait('M28 SCROLL_PRESENT', first['next'])
    print('Zoom key', key, 'end', zoom, 'elapsed_ms', zoom['ms'] - key['ms'], flush=True)
    e.call('step 500')
    e.call('record stop')
    e.screen(evidence / 'wiki-125.png')
    for direction, scancode in [('Down', '0x151'), ('Up', '0x149')]:
        key = e.key(scancode)
        result = e.wait('M28 SCROLL_PRESENT', zoom['next'])
        print('Scroll', direction, key, 'end', result, 'elapsed_ms', result['ms'] - key['ms'], flush=True)
        zoom = result
    e.tty("grep -E '^Vm(RSS|HWM):' /proc/$!/status >/dev/ttyS0; "
          "kill \"$!\"; wait \"$!\" 2>/dev/null; sync; echo 3 >/proc/sys/vm/drop_caches; "
          "printf 'M35_BENCH_%s\\n' CLEAN >/dev/ttyS0")
    cleaned = e.marker('CLEAN', zoom['next'])
    # Only retain the aggregate profiles for Wiki. Per-line glyph counts can
    # wrap the emulator's serial buffer during a long trace.
    for line in e.trace(pos).splitlines():
        if any(k in line for k in ('M27 PROFILE', 'M15 PROFILE', 'SCROLL_PRESENT', 'VmRSS', 'VmHWM')):
            print(line, flush=True)
    e.record(evidence / 'svg')
    e.tty("printf 'M35_BENCH_%s\\n' SVG >/dev/ttyS0; "
          f'{launch}file:///reading35/svg.html >/dev/ttyS0 2>&1 &')
    start = e.marker('SVG', cleaned['next'])
    finish = e.wait('M18 FINAL_PRESENT_US', start['next'])
    e.call('step 550')
    e.call('record stop')
    e.screen(evidence / 'svg-final.png')
    print('SVG launch', start, 'end', finish, 'elapsed_ms', finish['ms'] - start['ms'], flush=True)
    print(e.trace(start['next']), flush=True)

    e.tty('kill "$!"; wait "$!" 2>/dev/null; '
          f'{launch}file:///conformance/acid2.html#top >/dev/ttyS0 2>&1 &')
    acid = e.wait('M18 FINAL_PRESENT_US', finish['next'])
    e.call('step 300')
    e.screen(evidence / 'acid-before.png')
    pointer = '/interaction/guest-pointer'
    for name, x, y in [('hover', 155, 219), ('leave', 640, 15)]:
        e.tty(f"printf 'M35_BENCH_%s\n' WARP >/dev/ttyS0; {pointer} {x} {y}")
        start = e.marker('WARP', acid['next'])
        acid = e.wait('M28 SCROLL_PRESENT y=2597', start['next'], 40000)
        e.call('step 200')
        e.screen(evidence / f'acid-{name}.png')
        print('Nose', name, 'elapsed_ms', acid['ms'] - start['ms'], flush=True)
        print(e.trace(start['next']), flush=True)

    e.tty('kill "$!"; wait "$!" 2>/dev/null; '
          f'{launch}file:///conformance/zen-214.html >/dev/ttyS0 2>&1 &')
    zen = e.wait('M18 FINAL_PRESENT_US', acid['next'])
    for _ in range(2):
        e.call('key down 0x1d')
        e.key('0x0c')
        e.call('key up 0x1d')
        zen = e.wait('M28 SCROLL_PRESENT', zen['next'])
        e.call('step 225')
    e.screen(evidence / 'zen-214-50.png')
    print(e.trace(zen['at'] - 1200), flush=True)
    e.call('quit')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('trial')
    parser.add_argument('binary')
    args = parser.parse_args()
    vm = args.root / 'reading35' / f'vm-{args.trial}'
    evidence = args.root / 'reading35' / f'evidence-{args.trial}'
    evidence.mkdir(exist_ok=True)
    endpoint = vm / 'automation.sock'
    with (evidence / 'emulator.log').open('wb') as log:
        child = subprocess.Popen(
            [str(args.root / 'emulator/src/86Box'), '-P', str(vm), '-R',
             str(args.root / 'roms'), '-N', '--automation', f'unix:{endpoint}',
             '--automation-hold', '--automation-seed', '486'],
            stdout=log, stderr=log, env=os.environ | {'SDL_AUDIODRIVER': 'dummy'},
        )
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
                deadline = time.monotonic() + 25
                while True:
                    try:
                        conn.connect(str(endpoint))
                        break
                    except (FileNotFoundError, ConnectionRefusedError):
                        if child.poll() is not None or time.monotonic() > deadline:
                            raise
                        time.sleep(0.1)
                conn.settimeout(200)
                with conn.makefile('rwb') as stream:
                    benchmark(Emulator(stream), args.binary, evidence)
        finally:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(5)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()


if __name__ == '__main__':
    main()
