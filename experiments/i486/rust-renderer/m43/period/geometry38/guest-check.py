from pathlib import Path
from runpy import run_path

base = Path('/benchmark')
driver = run_path(str(base / 'reading35/benchmark-86box.py'))
launch = 'M15_PROFILE=1 M25_EAGER_IMAGES=1 /geometry38/weststar --x11 '


def check(e, binary, evidence):
    print('Machine', e.call('info'), flush=True)
    e.call('step 12000')
    e.key('0x3b')
    e.call('step 5180')
    e.key('0x1c')
    try:
        boot = e.wait('press Enter for a shell', 0, 155000)
    except RuntimeError:
        e.screen(evidence / 'boot-timeout.png')
        raise
    e.tty('')
    e.call('step 3500')
    e.tty('fb=/sys/class/graphics/fb0; echo V:800x600p-60 >$fb/mode; '
          'echo 16 >$fb/bits_per_pixel; echo 800,600 >$fb/virtual_size')
    e.tty('mkdir -p /tmp/.X11-unix; chmod 1777 /tmp/.X11-unix; '
          'Xfbdev :0 -fb /dev/fb0 -ac -nolisten tcp '
          '-fp /usr/share/fonts/terminus,built-ins >/tmp/m37-x.log 2>&1 &')
    e.call('step 7000')
    e.tty("export DISPLAY=:0; printf 'M35_BENCH_%s\\n' READY >/dev/ttyS0")
    ready = e.marker('READY', boot['next'])
    print('X11 ready', ready, flush=True)
    e.tty(f'{launch}file:///conformance/acid2.html#top >/dev/ttyS0 2>&1 &')
    stage = e.wait('M18 FINAL_PRESENT_US', ready['next'])
    e.call('step 350')
    e.screen(evidence / 'acid-100.png')

    def key_codes(codes, position):
        e.call('key down ' + ' '.join(codes[:-1]))
        key = e.key(codes[-1])
        e.call('key up ' + ' '.join(reversed(codes[:-1])))
        result = e.wait('M28 SCROLL_PRESENT', position['next'], 65000)
        e.call('step 250')
        print('Reflow', codes, 'elapsed_ms', result['ms'] - key['ms'], flush=True)
        return result

    for zoom, codes in [(75, ['0x1d', '0x0c']), (50, ['0x1d', '0x0c']),
                        (100, ['0x1d', '0x0b']), (125, ['0x1d', '0x2a', '0x0d'])]:
        stage = key_codes(codes, stage)
        e.screen(evidence / f'acid-{zoom}.png')

    e.tty('kill "$!"; wait "$!" 2>/dev/null; '
          f'{launch}file:///conformance/zen-214.html >/dev/ttyS0 2>&1 &')
    stage = e.wait('M18 FINAL_PRESENT_US', stage['next'])
    for _ in range(2):
        stage = key_codes(['0x1d', '0x0c'], stage)
    e.screen(evidence / 'zen-50.png')
    for _ in range(3):
        e.key('0x151')
        stage = e.wait('M28 SCROLL_PRESENT', stage['next'], 65000)
        e.call('step 250')
    e.screen(evidence / 'zen-50-3.png')
    e.tty("grep -E '^Vm(RSS|HWM):' /proc/$!/status >/dev/ttyS0; "
          "printf 'M35_BENCH_%s\\n' COMPLETE >/dev/ttyS0")
    finish = e.marker('COMPLETE', stage['next'])
    print(e.trace(stage['next']), flush=True)
    print('Guest checks complete', finish, flush=True)

    e.call('quit')


driver['main'](check)
