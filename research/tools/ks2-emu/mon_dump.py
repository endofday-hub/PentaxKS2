#!/usr/bin/env python3
# Connect to QEMU QMP, dump guest RAM windows via pmemsave, then analyze.
import socket, sys, time, os, struct, json

HOST, PORT = "127.0.0.1", 55556
OUT = sys.argv[1] if len(sys.argv) > 1 else "."

s = socket.create_connection((HOST, PORT), timeout=10)
s.settimeout(8)
f = s.makefile("rwb", buffering=0)

def readmsg():
    line = f.readline()
    return json.loads(line) if line.strip() else {}

def send(obj):
    f.write((json.dumps(obj) + "\r\n").encode())

greeting = readmsg()
send({"execute": "qmp_capabilities"})
print("caps:", readmsg())

def pmemsave(addr, size, path):
    send({"execute": "pmemsave", "arguments": {"val": addr, "size": size, "filename": path}})
    r = readmsg()
    print("pmemsave 0x%08x +0x%x -> %s : %s" % (addr, size, os.path.basename(path), r))
    return "return" in r

pmemsave(0x40000000, 0x40, os.path.join(OUT, "head40.bin"))
pmemsave(0x41050000, 0x20000, os.path.join(OUT, "ram.bin"))

# PC via query-registers is not generic; use HMP passthrough for info registers
send({"execute": "human-monitor-command", "arguments": {"command-line": "info registers"}})
reg = readmsg()
regtxt = reg.get("return", "")
for line in regtxt.splitlines():
    if "R15" in line or line.strip().startswith(("PC=", "pc=")) or "PC=" in line:
        print("PC:", line.strip())
s.close()

# ---- analyze ----
def rd(path):
    with open(path, "rb") as fp: return fp.read()

main = rd("/mnt/c/Users/KyungheeKwon/orca/projects/PentaxKS2/research/ks2_main.bin")
head = rd(os.path.join(OUT, "head40.bin"))
ram  = rd(os.path.join(OUT, "ram.bin"))

print("\n=== identity-map sanity (phys 0x40000000 vs ks2_main.bin[0:16]) ===")
print("qemu:", head[:16].hex())
print("file:", main[:16].hex())
print("match:", head[:16] == main[:16])

RAM_BASE = 0x41050000
def hexdump(va, n=128):
    off = va - RAM_BASE
    print("\n--- RAM @ 0x%08x (%d bytes) ---" % (va, n))
    for i in range(0, n, 16):
        row = ram[off+i:off+i+16]
        if len(row) < 16: break
        words = " ".join("%08x" % struct.unpack_from("<I", row, j)[0] for j in range(0, 16, 4))
        print("0x%08x: %s" % (va+i, words))

print("\n### KP SETS address 0x41056928 (does K-S2 reuse it?) ###")
hexdump(0x41056928, 0x80)
print("\n### candidate SETS 0x41060000 ###")
hexdump(0x41060000, 0x80)
print("\n### candidate SETS 0x41060070 ###")
hexdump(0x41060070, 0x40)

print("\n=== non-zero region map over 0x41050000..0x41070000 (per 0x100 block, >8 nz) ===")
for b in range(0, len(ram), 0x100):
    blk = ram[b:b+0x100]
    nzb = sum(1 for x in blk if x)
    if nzb > 8:
        print("0x%08x: %3d/256 nz  first8w: %s" % (
            RAM_BASE+b, nzb,
            " ".join("%08x" % struct.unpack_from("<I", blk, j)[0] for j in range(0, 32, 4))))
