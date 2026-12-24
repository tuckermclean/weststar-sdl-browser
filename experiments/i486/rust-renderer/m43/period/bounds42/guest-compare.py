from pathlib import Path
from runpy import run_path

base = Path('/benchmark')
driver = run_path(str(base / 'reading35/benchmark-86box.py'))
launch = 'M15_PROFILE=1 M25_EAGER_IMAGES=1 /header39/weststar --x11 '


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


    fixture = '<!doctype html><style>body{margin:0}p{margin:60px 0 0 65px}</style><p><input name=first value=one></p><p><input name=second value=two></p>'
    e.tty("printf %s '" + fixture + "' >/tmp/focus.html")
    position = ready['next']
    for build, path in [('previous', '/damage41/weststar'), ('bounds', binary)]:
        for page, url, inputs in [
            ('acid2', 'file:///conformance/acid2.html#top', [(155,219), (640,15)] * 2),
            ('focus', 'file:///tmp/focus.html', ['0x0f', '0x0f', '0x01'] * 2),
        ]:
            e.tty(f'/interaction/guest-pointer 640 15; M15_PROFILE=1 M25_EAGER_IMAGES=1 {path}'
                  f' --x11 {url} >/dev/ttyS0 2>&1 &')
            stage = e.wait('M18 FINAL_PRESENT_US', position, 120000)
            e.call('step 350')
            for i, event in enumerate(inputs):
                if page == 'acid2':
                    x, y = event
                    e.tty(f"printf 'M35_BENCH_%s\\n' WARP >/dev/ttyS0; /interaction/guest-pointer {x} {y}")
                    start = e.marker('WARP', stage['next'])
                    after = start['next']
                else:
                    start = e.key(event)
                    after = stage['next']
                stage = e.wait('M28 SCROLL_PRESENT', after, 65000)
                e.call('step 250')
                e.screen(evidence / f'{build}-{page}-{i}.png')
                print(f'Result {build} {page} {i} elapsed_ms={stage["ms"]-start["ms"]}', flush=True)
                print(e.trace(after), flush=True)
            e.tty('kill "$!"; wait "$!" 2>/dev/null; '
                  "printf 'M35_BENCH_%s\\n' NEXT >/dev/ttyS0")
            position = e.marker('NEXT', stage['next'])['next']
    print('Comparison complete', flush=True)
    e.call('quit')


driver['main'](check)
