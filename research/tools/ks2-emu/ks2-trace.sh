#!/bin/bash
set -u
B="$HOME/.cache/pentax-rom/ks2"
Q="$HOME/.cache/pentax-rom/qemu-build"
E="$HOME/ks2port/pentax-rom/prime-iv/emulator"
QEMU="$Q/qemu-system-arm"
PLUGIN="$Q/contrib/plugins/libk1hle.so"
WATCH="$Q/contrib/plugins/libsetswatch.so"
U="/mnt/c/Users/KyungheeKwon/orca/projects/PentaxKS2/research/ks2-unlock-once"
CON="$B/console-trace.txt"
TLOG="$B/setswatch.log"

MKSD_ROOT="$U/00077860.551 $U/DEVELOP.MOD" python3 -I "$E/mksd.py" "$B/sd.img" 256 100_0101 >/dev/null 2>&1
echo "sd.img rebuilt"
: > "$CON"; : > "$TLOG"

"$QEMU" -icount shift=3,align=on \
    -M "pentax-ks2,nand-image=$B/nand.img,door-open=on" \
    -display none -monitor none \
    -chardev "file,path=$CON,id=con" -serial chardev:con \
    -plugin "$PLUGIN,model=ks2,sric=ok" \
    -plugin "$WATCH,lo=0x41060000,hi=0x41060100" \
    -d plugin -D "$TLOG" \
    -drive if=sd,format=raw,file="$B/sd.img" &
QPID=$!
echo "QEMU pid $QPID (traced boot, slower)..."

HANG=0
for i in $(seq 1 120); do
  if [ "$HANG" = 0 ] && grep -qE "mwusb_initialize|M100 is not connected|CameraCo" "$CON" 2>/dev/null; then
    echo "hang marker at ~$((i*4))s; letting LV/develop run +40s"; HANG=$i
  fi
  if [ "$HANG" != 0 ] && [ $((i - HANG)) -ge 10 ]; then
    echo "stopping trace"; break
  fi
  if ! kill -0 "$QPID" 2>/dev/null; then echo "QEMU exited early"; break; fi
  sleep 4
done
echo "--- console tail ---"; tail -3 "$CON" | tr -cd '\11\12\40-\176\n'
echo "=== killing qemu ==="
kill "$QPID" 2>/dev/null; sleep 1; kill -9 "$QPID" 2>/dev/null
echo "trace log size:"; wc -l "$TLOG"
echo "=== summarize ==="
python3 -I "$HOME/ks2port/trace_sum.py" "$TLOG"
echo done
