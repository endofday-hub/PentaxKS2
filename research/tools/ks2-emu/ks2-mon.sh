#!/bin/bash
set -u
B="$HOME/.cache/pentax-rom/ks2"
Q="$HOME/.cache/pentax-rom/qemu-build"
E="$HOME/ks2port/pentax-rom/prime-iv/emulator"
QEMU="$Q/qemu-system-arm"
PLUGIN="$Q/contrib/plugins/libk1hle.so"
U="/mnt/c/Users/KyungheeKwon/orca/projects/PentaxKS2/research/ks2-unlock-once"
CON="$B/console-mon.txt"
DUMP="$B/dumps"
mkdir -p "$DUMP"

MKSD_ROOT="$U/00077860.551 $U/DEVELOP.MOD" python3 -I "$E/mksd.py" "$B/sd.img" 256 100_0101 >/dev/null 2>&1
echo "sd.img rebuilt"
: > "$CON"

"$QEMU" -icount shift=3,align=on \
    -M "pentax-ks2,nand-image=$B/nand.img,door-open=on" \
    -display none \
    -qmp tcp:127.0.0.1:55556,server,nowait \
    -chardev "file,path=$CON,id=con" -serial chardev:con \
    -plugin "$PLUGIN,model=ks2,sric=ok" \
    -drive if=sd,format=raw,file="$B/sd.img" &
QPID=$!
echo "QEMU pid $QPID, waiting for hang marker..."

for i in $(seq 1 90); do
  if grep -qE "mwusb_initialize|M100 is not connected|CameraCo" "$CON" 2>/dev/null; then
    echo "hang marker seen at ~$((i*6))s"; break
  fi
  if ! kill -0 "$QPID" 2>/dev/null; then echo "QEMU exited early"; break; fi
  sleep 6
done
echo "--- console tail ---"; tail -4 "$CON" | tr -cd '\11\12\15\40-\176\n'
sleep 6
echo "=== monitor dump + analyze ==="
python3 -I "$HOME/ks2port/mon_dump.py" "$DUMP"
echo "=== killing qemu ==="
kill "$QPID" 2>/dev/null; sleep 1; kill -9 "$QPID" 2>/dev/null
echo "done"
