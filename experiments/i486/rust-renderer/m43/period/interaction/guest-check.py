from pathlib import Path
from runpy import run_path

base = Path('/benchmark')
driver = run_path(str(base / 'reading35/benchmark-86box.py'))
launch = 'M15_PROFILE=1 M25_EAGER_IMAGES=1 /interaction/weststar --x11 '


def check(e, binary, evidence):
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
          '-fp /usr/share/fonts/terminus,built-ins >/tmp/m37-x.log 2>&1 &')
    e.call('step 7000')
    e.tty("export DISPLAY=:0; printf 'M35_BENCH_%s\\n' READY >/dev/ttyS0")
    ready = e.marker('READY', boot['next'])
    print('X11 ready', ready, flush=True)
    e.tty(f'{launch}file:///conformance/acid2.html#top >/dev/ttyS0 2>&1 &')
    stage = e.wait('M18 FINAL_PRESENT_US', ready['next'])
    e.call('step 350')
    e.screen(evidence / 'acid-before.png')

    for name, x, y in [('hover', 155, 219), ('leave', 640, 15)]:
        e.tty(f"printf 'M35_BENCH_%s\\n' WARP >/dev/ttyS0; /interaction/guest-pointer {x} {y}")
        start = e.marker('WARP', stage['next'])
        stage = e.wait('M28 SCROLL_PRESENT y=2597', start['next'], 35000)
        e.call('step 200')
        e.screen(evidence / f'acid-{name}.png')
        print('Nose', name, 'elapsed_ms', stage['ms'] - start['ms'], flush=True)
        print(e.trace(start['next']), flush=True)

    e.tty('kill "$!"; wait "$!" 2>/dev/null; '
          f'{launch}file:///conformance/zen-214.html >/dev/ttyS0 2>&1 &')
    stage = e.wait('M18 FINAL_PRESENT_US', stage['next'])
    for _ in range(2):
        e.call('key down 0x1d')
        e.key('0x0c')
        e.call('key up 0x1d')
        stage = e.wait('M28 SCROLL_PRESENT', stage['next'])
        e.call('step 250')
    e.screen(evidence / 'zen-214-50.png')
    print('Zen Garden 50% presented', stage, flush=True)
    e.tty("grep -E '^Vm(RSS|HWM):' /proc/$!/status >/dev/ttyS0; "
          "printf 'M35_BENCH_%s\\n' COMPLETE >/dev/ttyS0")
    finish = e.marker('COMPLETE', stage['next'])
    print(e.trace(stage['next']), flush=True)
    print('Guest checks complete', finish, flush=True)
    e.call('quit')


driver['main'](check)
