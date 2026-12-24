"""Verify the field contract using traces emitted by the staged CD binary."""
import json
from pathlib import Path
import sys

from runpy import run_path

events = run_path(str(Path(__file__).with_name('profile.py')))['events']


root = Path(sys.argv[1])
checks = {
    'test-render-memory/memory.log': {
        'M13.DOCUMENT': 'bytes', 'M18.FIRST_PRESENT_US': 'us', 'M18.FINAL_PRESENT_US': 'us',
        'M27.PROFILE': 'cascade_us', 'M33.MEMORY': 'available_kib',
        'M34.HISTORY_RESTORE': 'bytes', 'M33.BACK_PRESENT': 'bytes',
    },
    'test-scroll/incremental.log': {
        'M15.PROFILE': 'raster_us', 'M28.SCROLL_PRESENT': 'us', 'M31.SCROLL_CACHE': 'rows',
        'M33.FRAME': 'upload_rows',
    },
    'test-bounds/acid-nose-candidate.log': {
        'M41.DAMAGE': 'pixels', 'M42.BANDS': 'bottom',
    },
    'detail.jsonl': {
        'M16.PAINT': 'total_ns', 'M17.TEXT': 'blit', 'M35.SVG': 'raster_us',
    },
}
for source, required in checks.items():
    lines = (root / source).read_text().splitlines()
    rows = [json.loads(line) for line in lines] if source.endswith('.jsonl') else list(events(lines))
    for event, field in required.items():
        assert any(item['event'] == event and field in item['values'] for item in rows), (source, event, field)
    if source.endswith('/memory.log'):
        assert [r['page'] for r in rows if r['event'] == 'M18.FINAL_PRESENT_US'] == [1, 2, 3, 4, 5, 6, 7]
    if source.endswith('.jsonl'):
        continue
    with (root / source).with_suffix('.jsonl').open('w') as output:
        for row in rows:
            print(json.dumps(row), file=output)

private = list(events(['M13 DOCUMENT https://private.test/?secret=999 bytes=101', 'M14 OPEN_US truncated']))
assert len(private) == 1 and private[0]['values'] == {'bytes': 101}
print('PASS: page boundaries, timings, caches, memory, paint, damage, and redaction')
