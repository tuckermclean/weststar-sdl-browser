#!/bin/sh
# QEMU correctness + feasibility, never historical CPU timing.
# M12B: the pinned BusyBox has no timeout applet; the host bounds each boot.
export PATH=/usr/bin:/usr/sbin:/bin:/sbin
export HOME=/tmp/m12-home DISPLAY=:0 LC_ALL=C
mkdir -p /proc /sys /dev /tmp /results
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev 2>/dev/null || true
mount -o remount,rw /
mkdir -p "$HOME" /tmp/.X11-unix
chmod 1777 /tmp /tmp/.X11-unix
echo M12_GUEST_BOOT
cat /proc/cpuinfo | head -25
cat /proc/meminfo | head -12
ifconfig lo 127.0.0.1 up || { echo M12_GUEST_FAIL loopback; sync; exec sleep 99999; }
for cmd in busybox Xvfb dillo dilloc ifconfig cmp; do
  command -v "$cmd" >/dev/null 2>&1 || { echo "M12_GUEST_FAIL missing $cmd"; sync; exec sleep 99999; }
done
busybox httpd -p 127.0.0.1:8080 -h /corpus -f -vv > /results/http.log 2>&1 &
hp=$!
sleep .2
kill -0 "$hp" || { echo M12_GUEST_FAIL httpd; cat /results/http.log; sync; exec sleep 99999; }
base=http://127.0.0.1:8080
Xvfb :0 -screen 0 800x480x24 -fbdir /tmp -ac -nolisten tcp > /results/xvfb.log 2>&1 &
xp=$!
i=0
while [ ! -S /tmp/.X11-unix/X0 ]; do
  if ! kill -0 "$xp" || [ "$i" -gt 50 ]; then echo M12_GUEST_FAIL Xvfb; cat /results/xvfb.log; sync; exec sleep 99999; fi
  i=$((i+1)); sleep .1
done
sleep .5
dillo --version
dillo -f -g 800x480+0+0 "$base/blank/index.html" > /results/dillo.log 2>&1 &
dp=$!; export DILLO_PID=$dp
wait_ready() {
  i=0
  while [ "$i" -lt 240 ]; do
    kill -0 "$dp" || return 1
    if dilloc ping >/dev/null 2>&1 && dilloc ready >/dev/null 2>&1 && dilloc url 2>/dev/null | grep -q "/$1/index.html"; then return 0; fi
    i=$((i+1)); sleep .25
  done
  return 1
}
if ! wait_ready blank; then echo M12_GUEST_FAIL blank; cat /results/dillo.log; sync; exec sleep 99999; fi
sleep 1
cp /tmp/Xvfb_screen0 /results/blank.xwd || { echo M12_GUEST_FAIL framebuffer; sync; exec sleep 99999; }
for case in simple wikipedia-486 zen-214 flex-grid; do
  echo "M12_GUEST_START $case"
  cat /proc/uptime
  dilloc open "$base/$case/index.html" || { echo "M12_GUEST_FAIL open $case"; sync; exec sleep 99999; }
  if ! wait_ready "$case"; then echo "M12_GUEST_FAIL ready $case"; cat /results/dillo.log; sync; exec sleep 99999; fi
  cat /proc/uptime
  sleep 1
  cp /tmp/Xvfb_screen0 "/results/$case.xwd" || { echo M12_GUEST_FAIL screenshot; sync; exec sleep 99999; }
  if cmp -s "/results/$case.xwd" /results/blank.xwd; then echo "M12_GUEST_FAIL blank-frame $case"; sync; exec sleep 99999; fi
  echo "M12_GUEST_READY $case"
  grep -E 'VmRSS|VmHWM' "/proc/$dp/status"
  grep -E 'VmRSS|VmHWM' "/proc/$xp/status"
  grep -E 'MemFree|MemAvailable|SwapTotal' /proc/meminfo
done
echo M12_GUEST_SYNC
sync
echo M12_GUEST_OK
exec sleep 99999
