#!/usr/bin/env python3
"""Locate the K-S2 debug-script (startup.ttl) entry mechanism in the main image:
the C:\\script path table and the code that references it (the ttl executor).

Usage: python3 scan_debug_entry.py ks2_main.bin
Findings (K-S2 fw 1.20): path table 0x40d00dc8 = {startup.ttl 0x40b18e90, shutdown.ttl 0x40b18e78};
executor FUN_404368e0 references startup.ttl at 0x404369f4 (decompile via FindTtl.java).
"""
import struct, sys

BASE = 0x40000000
img = open(sys.argv[1] if len(sys.argv) > 1 else "../../ks2_main.bin", "rb").read()


def cstr(va):
    off = va - BASE
    e = img.find(b"\x00", off)
    return img[off:e].decode("latin1", "replace")


def litrefs(va):
    n = struct.pack("<I", va)
    out, i = [], 0
    while True:
        j = img.find(n, i)
        if j < 0:
            break
        out.append(BASE + j)
        i = j + 1
    return out


# 1) find the "C:\script\startup.ttl" string and its path-table entry
scr = []
i = 0
needle = b"C:\\script\\"
while True:
    j = img.find(needle, i)
    if j < 0:
        break
    scr.append((BASE + j, cstr(BASE + j)))
    i = j + 1
print("script paths:")
for va, s in scr:
    print("  0x%08x %r  <- literal refs %s" % (va, s, [hex(x) for x in litrefs(va)]))

# 2) the executor is the code that references the table entry holding startup.ttl
for va, s in scr:
    if s.endswith("startup.ttl"):
        tbl = litrefs(va)
        for t in tbl:
            print("path 0x%08x is held at table 0x%08x; that table entry referenced by %s"
                  % (va, t, [hex(x) for x in litrefs(t)]))
