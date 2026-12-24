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

    e.tty("""sed 's|href="zen-source/214/214.css"|href="file:///conformance/zen-source/214/214.css"|; s|</head>|<style>header { background-image: none !important }</style></head>|' /conformance/zen-214.html >/tmp/zen-flat.html""")
    variants = (
        ('control', 'file:///conformance/zen-214.html', ''),
        ('no-header-images', 'file:///tmp/zen-flat.html', ''),
        ('legacy-text-draw', 'file:///conformance/zen-214.html', 'M17_SLOW_TEXT=1'),
    )
    position = ready['next']
    for name, url, setting in variants:
        e.tty(f"M15_PROFILE=1 M16_PROFILE=1 M25_EAGER_IMAGES=1 {setting} "
              f"{binary} --x11 {url} >/dev/ttyS0 2>&1 &")
        stage = e.wait('M18 FINAL_PRESENT_US', position, 145000)
        print(name, 'ready', stage['ms'], flush=True)
        for zoom in (75, 50):
            e.call('key down 0x1d')
            key = e.key('0x0c')
            e.call('key up 0x1d')
            marker = e.wait('M28 SCROLL_PRESENT', stage['next'], 155000)
            e.call('step 400')
            print(f'RESULT {name} zoom={zoom} elapsed_ms={marker["ms"] - key["ms"]}', flush=True)
            for line in e.trace(stage['next']).splitlines():
                if 'M27 PROFILE' in line or 'M15 PROFILE' in line or 'M16 PAINT' in line:
                    print(line, flush=True)
            stage = marker
        e.screen(evidence/f'{name}-50.png')
        e.tty('kill "$!"; wait "$!" 2>/dev/null; '
              "printf 'M35_BENCH_%s\\n' NEXT >/dev/ttyS0")
        position = e.marker('NEXT', stage['next'])['next']
    print('Profile complete', flush=True)
    e.call('quit')


driver['main'](check)
