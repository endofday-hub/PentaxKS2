#!/usr/bin/env python3
"""Scan a K-S2 main image for 32-bit literal pointers into the SETS RAM cluster (0x41060000-0x41063000),
listing each pointer value and the code locations that hold it. Used to strengthen the SETS base candidate:
CI fn 0x4024eb8c (and 0x40027ca0) load the base sequence 0x41060000, 0x41060040, 0x41060070, ... with
0x41060000/0x41060070 exactly 0x70 apart (matches KP SETS 0x41056928/0x41056998 spacing).

Usage: python3 scan_sets_ptrs.py ks2_main.bin
"""
import struct, sys

BASE = 0x40000000
LO, HI = 0x41060000, 0x41063000

img = open(sys.argv[1] if len(sys.argv) > 1 else "../../ks2_main.bin", "rb").read()
refs = {}
for off in range(0, len(img) - 4, 4):
    w = struct.unpack_from("<I", img, off)[0]
    if LO <= w < HI:
        refs.setdefault(w, []).append(BASE + off)

print("distinct 0x4106xxxx pointer literals: %d" % len(refs))
for v in sorted(refs):
    locs = refs[v]
    print("  ptr 0x%08x  x%d  at %s%s" % (v, len(locs), [hex(x) for x in locs[:6]], " ..." if len(locs) > 6 else ""))
