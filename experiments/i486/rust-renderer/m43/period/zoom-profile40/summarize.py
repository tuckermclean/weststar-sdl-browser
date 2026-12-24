"""Collect exclusive painter splits from the frozen 486 zoom run."""
import re
from collections import defaultdict
from pathlib import Path
import sys

results = {}
for line in Path(sys.argv[1]).read_text().splitlines():
    if match := re.match(r'RESULT (\S+) zoom=(\d+) elapsed_ms=(\d+)', line):
        name, zoom, ms = match.groups()
        result = results[(name, zoom)] = {
            'elapsed_s': int(ms) / 1000, 'bands': 0, 'paint': defaultdict(float)
        }
    elif line.startswith('M16 PAINT'):
        result['bands'] += 1
        for name, ns in re.findall(r'\b(\w+)_ns=(\d+)', line):
            result['paint'][name] += int(ns) / 1_000_000_000
    elif line.startswith(('M27 PROFILE', 'M15 PROFILE')):
        result.update({name + '_s': int(us) / 1_000_000
                       for name, us in re.findall(r'\b(\w+)_us=(\d+)', line)})

for (name, zoom), result in results.items():
    print(f'{name}, {zoom}%')
    for label, value in result.items():
        if label != 'paint':
            print(f'  {label} = {value:.3f}')
    for label, value in sorted(result['paint'].items(), key=lambda pair: -pair[1]):
        print(f'  paint_{label}_s = {value:.3f}')
