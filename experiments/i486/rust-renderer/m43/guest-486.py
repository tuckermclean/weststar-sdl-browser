"""Cold-boot the baseline on the held-clock 486 and sample the guest at presentation."""
import base64
from pathlib import Path
from runpy import run_path

driver = run_path(str(Path(__file__).resolve().parents[1] / 'm35' / 'benchmark-86box.py'))


def boot(e, evidence):
    print('Machine', e.call('info'), flush=True)
    e.call('step 12000')
    e.screen(evidence / 'post.png')
    e.key('0x3b')  # Continue past the empty floppy bay.
    e.call('step 5180')
    e.key('0x1c')
    for ms in (3100, 2000, 8500):
        status = e.call(f'step {ms}')
        e.screen(evidence / f'boot-{status["ms"]}.png')
    try:
        return e.wait('press Enter for a shell', 0, 150000)
    except RuntimeError:
        e.screen(evidence / 'boot-timeout.png')
        print('serial bytes', len(e.trace(0)), flush=True)
        raise


# Use the guest X server's XTEST protocol, including when no mouse is attached.
# The local test page covers the test coordinate with an ordinary file link.
CLICK = r"""
socket(S,1,1,0) or die $!;
connect(S,pack('v',1)."/tmp/.X11-unix/X0\0") or die $!;
sub receive {
    my ($n)=@_;
    my $data="";
    while(length($data)<$n){
        sysread(S,$data,$n-length($data),length($data)) or die "short X11 reply";
    }
    return $data;
}
syswrite(S,pack('CCvvvvv',108,0,11,0,0,0,0));
my $header=receive(8);
die "X11 handshake" unless ord($header)==1;
receive(unpack('x6v',$header)*4);
syswrite(S,pack('CCvvv',98,0,4,5,0)."XTEST\0\0\0");
my $extension=receive(32);
die "XTEST unavailable" unless ord(substr($extension,8,1));
my $xtest=ord(substr($extension,9,1));
for my $type (6,4,5){
    syswrite(S,pack('CCvCCx18vvx8',$xtest,2,9,$type,$type==6?0:1,90,110));
}
syswrite(S,pack('CCv',43,0,1));
die "XTEST failed" unless ord(receive(32))==1;
"""


def prepare(e):
    def shell(command):
        e.tty(command)
        e.call('step 1000')

    # Leave enough time for the guest to consume the 115200 baud UART.
    encoded = base64.b64encode(CLICK.encode()).decode()
    for offset in range(0, len(encoded), 100):
        shell(f'echo {encoded[offset:offset+100]} >>/tmp/click.b64')
    shell('base64 -d /tmp/click.b64 >/tmp/click.pl')
    shell("echo '<a href=file:///b.html style=display:block;width:700px;height:400px;background:blue>Test link</a>' >/a.html")
    shell("echo '<h1>Linked page</h1>' >/b.html")


def keypress(e, key, *modifiers):
    if modifiers:
        e.call('key down ' + ' '.join(modifiers))
    press = e.key(key)
    if modifiers:
        e.call('key up ' + ' '.join(reversed(modifiers)))
    return press


def check(e, binary, evidence):
    booted = boot(e, evidence)
    print('Shell', booted, flush=True)
    e.tty('')
    e.call('step 3500')
    e.tty('swapoff -a; cat /proc/swaps >/dev/ttyS0; head -5 /proc/meminfo >/dev/ttyS0')
    e.call('step 1800')
    e.tty('export DISPLAY=:0')
    e.call('step 700')
    key = e.tty(f'M15_PROFILE=1 {binary} file:///weststar/corpus/wikipedia-486/index.html >/dev/ttyS0 2>&1 &')
    e.call('step 1500')
    e.tty('pid=$!')
    pos = booted['next']
    try:
        for label in ['first', 'down1', 'down2', 'down3', 'down4', 'zoom', 'address', 'link', 'back']:
            if label == 'zoom':
                key = keypress(e, '0x0d', '0x1d', '0x2a')
            elif label == 'address':
                prepare(e)
                keypress(e, '0x26', '0x1d')
                for code in (0x35, 0x1e, 0x34, 0x23, 0x14, 0x32, 0x26):  # /a.html
                    e.key(hex(code))
                key = e.key('0x1c')
            elif label == 'link':
                key = e.tty('perl /tmp/click.pl >/dev/ttyS0 2>&1')
            elif label == 'back':
                key = keypress(e, '0x14b', '0x38')
            elif label.startswith('down'):
                key = e.key('0x151')
            scroll = label.startswith('down') or label == 'zoom'
            end = e.wait('M28 SCROLL_PRESENT' if scroll else 'M18 FINAL_PRESENT_US', pos, 110000)
            e.call('step 700')
            e.screen(evidence / (label + '.png'))
            e.tty("grep -E '^Vm(RSS|HWM)' /proc/$pid/status >/dev/ttyS0; head -5 /proc/meminfo >/dev/ttyS0; "
                  "printf 'M35_BENCH_%s\\n' DONE >/dev/ttyS0")
            done = e.marker('DONE', end['next'])
            trace = e.trace(pos)
            print('Result', label, end['ms'] - key['ms'], trace, flush=True)
            if label.startswith('down'):
                assert f"M28 SCROLL_PRESENT y={480 * int(label[-1])} " in trace
            if label == 'link':
                assert 'M13 DOCUMENT file:///b.html' in trace
            if label == 'back':
                assert 'M34 HISTORY_RESTORE' in trace or 'M13 DOCUMENT file:///a.html' in trace
            assert 'VmRSS:' in trace
            pos = done['next']
    finally:
        e.screen(evidence / 'last.png')
        e.tty('dmesg | tail -12 >/dev/ttyS0')
        e.call('step 2500')
        print(e.trace(pos)[-1800:], flush=True)
        e.call('quit')


if __name__ == '__main__':
    driver['main'](check)
