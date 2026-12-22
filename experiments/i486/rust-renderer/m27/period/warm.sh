#!/bin/sh
set -eu

cd /weststar
browser=${1:?expected browser}
case "$browser" in
    weststar|weststar-base|dillo|weststar-tuned) ;;
    *) exit 2 ;;
esac


system=/weststar/dillo-root
loader=$system/lib/ld-musl-i386.so.1
libs=$system/lib:$system/usr/lib
busybox=$system/bin/busybox
export LC_ALL=C DISPLAY=:0 FONTCONFIG_FILE=/weststar/fonts.conf
export HOME=/tmp/weststar-warm-home
mkdir -p "$HOME" /tmp/.X11-unix /tmp/compare-x11
chmod 1777 /tmp/.X11-unix

# Xvfb starts its keymap compiler through its configured /usr/bin path.
if [ ! -x /usr/bin/xkbcomp ]; then
    cat >/usr/bin/xkbcomp <<'APPSCRIPT'
#!/bin/sh
root=/weststar/dillo-root
exec "$root/lib/ld-musl-i386.so.1" --library-path "$root/lib:$root/usr/lib" "$root/usr/bin/xkbcomp" "$@"
APPSCRIPT
    chmod 755 /usr/bin/xkbcomp
fi
exec 3>/dev/ttyS0

killall gpm 2>/dev/null || true
fb=/sys/class/graphics/fb0
if [ "$(cat "$fb/bits_per_pixel")" = 8 ] &&
    grep -qx 'V:800x600p-60' "$fb/modes"; then
    echo V:800x600p-60 >"$fb/mode"
    echo 16 >"$fb/bits_per_pixel"
    echo 800,600 >"$fb/virtual_size"
fi
[ ! -w /sys/class/graphics/fbcon/cursor_blink ] ||
    echo 0 >/sys/class/graphics/fbcon/cursor_blink
"$loader" --library-path "$libs" "$busybox" ifconfig lo 127.0.0.1 up
"$loader" --library-path "$libs" "$busybox" httpd -f -p 127.0.0.1:8080 -h /weststar/corpus     >/tmp/compare-http.log 2>&1 &
httpd=$!
"$loader" --library-path "$libs" "$system/usr/bin/Xvfb" :0 -screen 0 800x480x24     -fbdir /tmp/compare-x11 -xkbdir "$system/usr/share/X11/xkb" -noreset -fp /usr/share/fonts/terminus,built-ins -ac -nolisten tcp     >/tmp/compare-x11.log 2>&1 &
xserver=$!
trap 'exit 1' HUP INT TERM
trap 'kill "$httpd" "$xserver" ${mirror:-} ${child:-} 2>/dev/null || true' EXIT
attempt=0
while [ ! -S /tmp/.X11-unix/X0 ] || [ ! -s /tmp/compare-x11/Xvfb_screen0 ]; do
    if ! kill -0 "$xserver" || [ "$attempt" -ge 75 ]; then
        echo "WESTSTAR_BENCH_FAILURE xvfb" >&3
        cat /tmp/compare-x11.log >&3
        exit 1
    fi
    attempt=$((attempt + 1))
    sleep 1
done
sleep 2
./mirror /tmp/compare-x11/Xvfb_screen0 >/tmp/compare-mirror.log 2>&1 &
mirror=$!
attempt=0
while ! grep -q '^MIRROR_READY' /tmp/compare-mirror.log; do
    if ! kill -0 "$mirror" || [ "$attempt" -ge 10 ]; then
        echo "WESTSTAR_BENCH_FAILURE mirror" >&3
        cat /tmp/compare-mirror.log /tmp/compare-x11.log >&3
        dmesg | tail -7 >&3
        exit 1
    fi
    attempt=$((attempt + 1))
    sleep 1
done


shift
if [ "$#" -eq 0 ]; then
    set -- simple wikipedia-486 zen-214 flex-grid
fi
echo "WARM_SERVER $browser" >&3
for page in "$@"; do
    case "$page" in
        simple|flex-grid) duration=14 ;;
        wikipedia-486) duration=65 ;;
        zen-214) duration=81 ;;
        webp) duration=36 ;;
        *) exit 2 ;;
    esac
    url="http://127.0.0.1:8080/warm/$page.html"
    log=/tmp/warm-browser.log
    case "$browser" in
        weststar) M25_VISIBLE_IMAGES=1 M15_PROFILE=1 ./stele-weststar --trusted-network --x11 "$url" >"$log" 2>&1 & ;;
        weststar-base) M25_VISIBLE_IMAGES=1 M15_PROFILE=1 ./stele-weststar-baseline --trusted-network --x11 "$url" >"$log" 2>&1 & ;;
        weststar-tuned) M25_VISIBLE_IMAGES=1 M27_DEFER_BACKGROUNDS=1 M27_CACHE_UA=1 M15_PROFILE=1 ./stele-weststar-tuned --trusted-network --x11 "$url" >"$log" 2>&1 & ;;
        dillo) "$loader" --library-path "$libs" "$system/usr/bin/dillo" -f -g 800x480+0+0 "$url" >"$log" 2>&1 & ;;
    esac
    child=$!
    if [ "$browser" != dillo ]; then
        attempt=0
        until grep -q 'M18 FINAL_PRESENT_US' "$log"; do
            if ! kill -0 "$child" || [ "$attempt" -ge 150 ]; then
                echo "WARM_FAILURE $browser $page kept-loading" >&3
                tail -30 "$log" >&3
                exit 1
            fi
            attempt=$((attempt + 1))
            sleep 1
        done
    fi
    if ! "$loader" --library-path "$libs" ./warm-click "$browser" "$page" >&3 2>&3; then
        echo "WARM_FAILURE $browser $page link" >&3
        tail -30 "$log" >&3
        exit 1
    fi
    sleep "$duration"
    grep -E '^Vm(RSS|HWM):' /proc/"$child"/status >&3 || true
    grep -E '^Vm(RSS|HWM):' /proc/"$xserver"/status >&3 || true
    grep -E '^MemAvailable:' /proc/meminfo >&3 || true
    tail -55 "$log" >&3
    echo "WARM_END $browser $page" >&3
    kill "$child" 2>/dev/null || true
    wait "$child" 2>/dev/null || true
    child=
    sleep 1
done
echo "WARM_DONE $browser" >&3
