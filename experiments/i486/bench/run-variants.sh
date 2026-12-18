#!/usr/bin/env bash
# Controlled 486 variants: unchanged fixtures and guest kernel, same run.
set -euo pipefail
cd "$(dirname -- "${BASH_SOURCE[0]}")/../../.."
d=out/w07e
ev=$d/evidence
mkdir -p "$ev"
cp -a out/bench/root "$d/root"
forbidden='[[:space:]](hb_|FT_|Fc[A-Z]|fribidi_|SDL_|JS_|cairo_|pango_|gtk_|wasm_runtime_|curl_|sqlite3_)'
# Save original bitmap evidence before running candidate tests.
cp out/bitmap.ppm "$ev/baseline-bitmap.ppm"
for n in glyph combined;do
 timeout 60 qemu-i386 -cpu 486 "$d/$n-bitmap.bin" | tee "$ev/$n-bitmap.log"
 cmp out/bitmap.ppm "$ev/baseline-bitmap.ppm"
 timeout 60 qemu-i386 -cpu 486 "$d/$n-bitmap-ranges.bin" | tee "$ev/$n-bitmap-ranges.log"
done
# Extra regression fixture: deliberately exercise clipped integer glyphs,
# fractional origins, italic/large/transparent fallback, mixed color and rise.
cat > "$d/root/fixtures/edge.html" <<'HTML'
<!doctype html><html><head><style>
body {margin:0;font:16px monospace;color:#123456;background:#fff}
p {margin:0;padding:0;line-height:20px}
.clip {width:61px;height:15px;overflow:hidden}
.fraction {position:relative;left:0.5px}
.fade {color:rgba(10,20,30,.5)}
</style></head><body>
<p class="clip">A<b>R</b> clipped text</p>
<p class="fraction">fractional origin <i>italic</i></p>
<p class="fade">transparent foreground</p>
<p>Latin: caf&eacute; &amp; <span style="font-size:24px">large</span> <sup>rise</sup></p>
</body></html>
HTML
result=0
for n in baseline io cacheoff glyph lto combined profile;do
 bin="$d/$n.bin";[[ $n != baseline && $n != cacheoff ]]||bin=out/render.bin
 if [[ $n == baseline || $n == cacheoff ]];then unstripped=out/render.unstripped;map=out/render.map;else unstripped="$d/$n.unstripped";map="$d/$n.map";fi
 readelf -h "$bin" > "$ev/$n.elf"
 grep -E 'Class:.*ELF32' "$ev/$n.elf";grep -E 'Machine:.*Intel 80386' "$ev/$n.elf"
 readelf -l "$bin" > "$ev/$n.segments";readelf -d "$bin" > "$ev/$n.dynamic"
 if grep -q INTERP "$ev/$n.segments"||grep -q NEEDED "$ev/$n.dynamic";then exit 1;fi
 nm -n -S "$unstripped" > "$ev/$n.symbols"
 if grep -E "$forbidden" "$ev/$n.symbols";then exit 1;fi
 if grep -Ei 'lib(harfbuzz|freetype|fontconfig|fribidi|SDL|quickjs|cairo|pango|gtk|wamr|glib|curl|sqlite)' "$map";then exit 1;fi
 stat -c %s "$bin" > "$ev/$n.bytes";sha256sum "$bin" > "$ev/$n.sha256"
 cache=on;[[ $n != cacheoff ]]||cache=off
 # Complete byte equality to baseline for all four trusted fixtures.
 for case in w06 article stress edge;do
   out="$ev/$n-$case.ppm"
   env NS_LAYOUT_CACHE=$([[ $cache == off ]]&&echo 0||echo 1) timeout 60 qemu-i386 -cpu 486 "$bin" "$d/root/fixtures/$case.html" "$out" 800 480 > "$ev/$n-$case.host.log" 2>&1
   if [[ $n != baseline ]];then cmp "$out" "$ev/baseline-$case.ppm"||{ echo "FAIL pixel parity $n $case";result=1; };fi
   sha256sum "$out" > "$ev/$n-$case.ppm.sha256"
   if [[ $n != baseline ]];then rm "$out";fi
 done
 cp "$bin" "$d/root/weststar";chmod +x "$d/root/weststar"
 xorriso -as mkisofs -R -o "$d/$n.iso" "$d/root" > "$ev/$n.iso.log" 2>&1
 set +e
 timeout --kill-after=10 180 qemu-system-i386 -machine pc,accel=tcg -cpu 486 -m 16 -smp 1 -display none -serial stdio -monitor none -nic none -no-reboot -kernel out/bench-input/vmlinuz-lowmem -drive "file=$d/$n.iso,media=cdrom,format=raw,if=ide" -append "root=/dev/sr0 rootfstype=iso9660 rootwait ro init=/bench-init console=ttyS0,115200n8 devtmpfs.mount=1 earlyprintk=serial,ttyS0,115200 loglevel=7 nokaslr panic=1 bench_engine=weststar bench_cache=$cache" > "$ev/$n.serial.log" 2>&1
 rc=$?
 set -e
 printf '\nHOST_QEMU_EXIT=%d\n' "$rc" >> "$ev/$n.serial.log"
 grep -E 'BENCH_(GUEST|RESULT|ERROR|DONE)|HOST_QEMU_EXIT' "$ev/$n.serial.log"||true
 if ! grep -q 'BENCH_DONE ok=1' "$ev/$n.serial.log";then tail -n 80 "$ev/$n.serial.log";result=1;fi
 rm "$d/$n.iso"
done
cp "$d/"*.map "$ev/"
python3 experiments/i486/bench/variant-summary.py "$ev" || result=1
exit "$result"
