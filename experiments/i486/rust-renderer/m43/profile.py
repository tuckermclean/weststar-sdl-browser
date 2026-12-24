"""Stream the CD browser's numeric diagnostics as per-navigation JSON lines."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

# Keep these names together as a compatibility contract for the integration.
GROUPS = {
    'page': ['M15_PROFILE'],
    'paint': ['M16_PROFILE', 'M17_STATS', 'M35_SVG_PROFILE'],
    'layout': ['M21_LAYOUT_DIAG', 'M23_LAYOUT_TRACE'],
    'network': ['M18_DEFER_IMAGES', 'M25_EAGER_IMAGES', 'M27_EAGER_BACKGROUNDS',
                'M30_EAGER_INTRINSIC', 'M34_CSS_SERIAL'],
    'geometry': ['M19_CSS_BUDGET_KIB', 'M20_DOC_BUDGET_KIB', 'M20_NO_PRUNE',
                 'M22_NO_CQ', 'M23_NO_RATIO_CALC', 'M27_CACHE_UA'],
    'render': ['M14_FULL_REDRAW', 'M16_CULL_MARGIN', 'M17_SLOW_TEXT', 'M21_NO_SVG',
               'M28_LEGACY_PRESENT', 'M28_FULL_IMAGE_REDRAW', 'M35_FILTERED_IMAGES',
               'M35_SVG_AA'],
    'pressure': ['M33_CACHE_KIB', 'M33_MEMINFO'],
}
LINE = re.compile(r'^M(\d\d) ([A-Z][A-Z0-9_]*)(?: |$)(.*)$')
NUMBER = re.compile(r'([a-z][a-z0-9_]*)=(-?\d+)(?:\s|$)')
METRICS = {
    '13': {'OPEN', 'DOCUMENT', 'CSS', 'IMAGE', 'PAINT'},
    '14': {'CSS', 'OPEN_US', 'SCROLL'},
    '15': {'PROFILE', 'PLAN', 'SPAN', 'GLOBAL'}, '16': {'PAINT'}, '17': {'TEXT'},
    '18': {'FIRST_PRESENT_US', 'PREVIEW_PRESENT_US', 'FINAL_PRESENT_US'},
    '19': {'CSS', 'ANCHOR'}, '20': {'CSS'}, '21': {'SVG'}, '22': {'CASCADE_LAYOUT', 'CQ'},
    '27': {'PROFILE'}, '28': {'PRESENT', 'SCROLL_PRESENT', 'IMAGE_DAMAGE'},
    '29': {'PAINT_BEGIN', 'PAINT_INTERRUPTED', 'SCROLL_INTERRUPTED', 'IMAGE_INTERRUPTED'},
    '30': {'IMAGE_REFLOW', 'IMAGE_RELAYOUT'},
    '31': {'SCROLL_CACHE'}, '33': {'MEMORY', 'FRAME', 'BAND_READY', 'BACK_SAVE', 'BACK_PRESENT'},
    '34': {'HISTORY_RESTORE', 'ASSET_REUSE'}, '35': {'SVG'},
    '41': {'RASTER', 'DAMAGE'}, '42': {'BANDS'},
}


def events(lines):
    page = 0
    preview = False
    for number, line in enumerate(lines, 1):
        # Guest serial output may prefix a renderer line with a shell prompt.
        # A URL or ordinary log message containing a marker must not start a page.
        prefix, prompt, tail = line.partition('root@monolith / # ')
        if prompt and ('\x1b' in prefix or prefix.strip().endswith('■')):
            line = tail
        line = line.strip()
        if line.startswith(('M15 plan ', 'M15 span ')):
            line = line[:4] + line[4:8].upper() + line[8:]
        match = LINE.match(line)
        if not match:
            continue
        family, name, data = match.groups()
        if name not in METRICS.get(family, ()):
            continue
        if name == 'BACK_PRESENT':
            page += 1
            preview = True
        elif name in ('DOCUMENT', 'HISTORY_RESTORE'):
            if not preview:
                page += 1
            preview = False
        # URLs can contain text resembling a key=value counter. Keep only
        # the renderer's final byte count for resource lines.
        if family == '13' and name in ('DOCUMENT', 'CSS', 'IMAGE'):
            data = data.rpartition(' ')[2]
            if data.isdecimal():
                data = 'bytes=' + data
        fields = {key: int(value) for key, value in NUMBER.findall(data)}
        if name == 'SPAN' and re.fullmatch(r'-?\d+ -?\d+', data):
            fields['top'], fields['bottom'] = map(int, data.split())
        if name.endswith('_US'):
            value = data.split(' ', 1)[0]
            if not value.isdecimal():
                continue
            fields['us'] = int(value)
        if name in ('OPEN', 'RASTER', 'SVG', 'PAINT_BEGIN'):
            size = re.search(r'(\d+)x(\d+)', data)
            if size:
                fields.update(width=int(size[1]), height=int(size[2]))
        yield dict(schema=1, line=number, page=page, event=f'M{family}.{name}', values=fields)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--detail', action='store_true', help='Also measure paint stages, text and SVG')
    parser.add_argument('--check', type=Path, help='Check compiled profiling controls in a CD executable')
    parser.add_argument('command', nargs=argparse.REMAINDER, help='-- browser [arguments], or read stdin')
    args = parser.parse_args()
    if args.check:
        binary = args.check.read_bytes()
        missing = [name for group in GROUPS.values() for name in group if name.encode() not in binary]
        if missing:
            parser.error('missing controls: ' + ', '.join(missing))
        return
    command = args.command
    if command[:1] == ['--']:
        command = command[1:]
    if not command:
        for event in events(sys.stdin):
            print(json.dumps(event), flush=True)
        return
    settings = GROUPS['page'] + (GROUPS['paint'] if args.detail else [])
    env = os.environ | dict.fromkeys(settings, '1')
    started = time.monotonic_ns()
    with subprocess.Popen(command, env=env, stderr=subprocess.PIPE, stdout=sys.stderr,
                          text=True, errors='replace') as guest:
        for event in events(guest.stderr):
            event['host_elapsed_us'] = (time.monotonic_ns() - started) // 1000
            print(json.dumps(event), flush=True)
        sys.exit(guest.wait())


if __name__ == '__main__':
    main()
