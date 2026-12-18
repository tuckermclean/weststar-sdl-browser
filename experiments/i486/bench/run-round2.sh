#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname -- "${BASH_SOURCE[0]}")/../../.."
d=out/w07e2;ev=$d/evidence
mkdir -p "$ev"
cp -a out/w07e/root "$d/root"
cp out/w07e/combined.bin "$d/root/weststar"
for n in original compact;do qemu-i386 -cpu 486 "$d/sizes-$n.bin" | tee "$ev/sizes-$n.log";done
timeout 60 qemu-i386 -cpu 486 "$d/compact-cascade.bin" | tee "$ev/compact-cascade.log"
cat > "$d/root/fixtures/complex.html" <<'HTML'
<!doctype html><html><head><style>
html,body{margin:0;background:white;color:#111;font:16px monospace}
.grid{display:grid;grid-template-columns:[a] 3em [b] minmax(2em,1fr) [c];width:220px;gap:3px}
.grid>div{background:linear-gradient(90deg,#204080,#a0c0e0);height:32px}
.transform{width:100px;height:22px;transform:translate(1em,2px);background:#cde}
.transform.small{font-size:12px}.transform.big{font-size:20px}
.invalid{grid-template-columns:repeat(auto-fit,1fr);color:#060}
.shadow{box-shadow:2px 2px 1px #ccc;width:calc(10em + 5px);background:#eee}
</style></head><body><div class="grid"><div>A</div><div>B</div></div>
<div class="transform small">Small</div><div class="transform big">Big</div>
<div class="shadow">Shadow</div><div class="invalid">Invalid grid rule</div>
</body></html>
HTML
forbidden='[[:space:]](hb_|FT_|Fc[A-Z]|fribidi_|SDL_|JS_|cairo_|pango_|gtk_|wasm_runtime_|curl_|sqlite3_)'
result=0
for n in baseline lifetime compact both profile2 compact-profile;do
 bin="$d/$n.bin";u="$d/$n.unstripped";map="$d/$n.map"
 if [[ $n == baseline ]];then bin=out/w07e/combined.bin;u=out/w07e/combined.unstripped;map=out/w07e/combined.map;fi
 readelf -h "$bin" > "$ev/$n.elf"
 grep -E 'Class:.*ELF32' "$ev/$n.elf";grep -E 'Machine:.*Intel 80386' "$ev/$n.elf"
 readelf -l "$bin" > "$ev/$n.segments";readelf -d "$bin" > "$ev/$n.dynamic"
 if grep -q INTERP "$ev/$n.segments"||grep -q NEEDED "$ev/$n.dynamic";then exit 1;fi
 nm -n -S "$u" > "$ev/$n.symbols"
 if grep -E "$forbidden" "$ev/$n.symbols";then exit 1;fi
 if grep -Ei 'lib(harfbuzz|freetype|fontconfig|fribidi|SDL|quickjs|cairo|pango|gtk|wamr|glib|curl|sqlite)' "$map";then exit 1;fi
 stat -c %s "$bin" > "$ev/$n.bytes";sha256sum "$bin" > "$ev/$n.sha256"
 for case in w06 article stress edge complex;do
   # Instrumented profiles run original raster; correctness against optimized baseline remains mandatory.
   out="$ev/$n-$case.ppm"
   timeout 60 qemu-i386 -cpu 486 "$bin" "$d/root/fixtures/$case.html" "$out" 800 480 > "$ev/$n-$case.host.log" 2>&1
   if [[ $n != baseline ]];then cmp "$out" "$ev/baseline-$case.ppm"||{ echo "FAIL pixel parity $n $case";result=1; };fi
   sha256sum "$out" > "$ev/$n-$case.ppm.sha256"
   if [[ $n != baseline ]];then rm "$out";fi
 done
 cp "$bin" "$d/root/weststar";chmod +x "$d/root/weststar"
 xorriso -as mkisofs -R -o "$d/$n.iso" "$d/root" > "$ev/$n.iso.log" 2>&1
 set +e
 timeout --kill-after=10 180 qemu-system-i386 -machine pc,accel=tcg -cpu 486 -m 16 -smp 1 -display none -serial stdio -monitor none -nic none -no-reboot -kernel out/bench-input/vmlinuz-lowmem -drive "file=$d/$n.iso,media=cdrom,format=raw,if=ide" -append "root=/dev/sr0 rootfstype=iso9660 rootwait ro init=/bench-init console=ttyS0,115200n8 devtmpfs.mount=1 earlyprintk=serial,ttyS0,115200 loglevel=7 nokaslr panic=1 bench_engine=weststar" > "$ev/$n.serial.log" 2>&1
 rc=$?
 set -e
 printf '\nHOST_QEMU_EXIT=%d\n' "$rc" >> "$ev/$n.serial.log"
 grep -E 'BENCH_(GUEST|RESULT|ERROR|DONE)|HOST_QEMU_EXIT' "$ev/$n.serial.log"||true
 if ! grep -q 'BENCH_DONE ok=1' "$ev/$n.serial.log";then tail -n 80 "$ev/$n.serial.log";result=1;fi
 rm "$d/$n.iso"
done
cp "$d/"*.map "$ev/"
python3 experiments/i486/bench/round2-summary.py "$ev" || result=1
exit "$result"
