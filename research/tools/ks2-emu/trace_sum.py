#!/usr/bin/env python3
# Summarize setswatch trace: group accesses by PC, show offsets touched, RD/WR.
import sys, re, collections

path = sys.argv[1]
# line: WR off=0x0040 va=0x41060040 sz=4 pc=0x4024eb8c
pat = re.compile(r"(RD|WR) off=0x([0-9a-f]+) va=0x([0-9a-f]+) sz=(\d+) pc=0x([0-9a-f]+)")
by_pc = collections.defaultdict(lambda: {"RD": set(), "WR": set(), "n": 0, "sz": set()})
total = 0
first = []
with open(path, errors="replace") as f:
    for line in f:
        m = pat.search(line)
        if not m:
            continue
        op, off, va, sz, pc = m.group(1), int(m.group(2), 16), m.group(3), int(m.group(4)), m.group(5)
        total += 1
        if len(first) < 40:
            first.append(line.rstrip())
        e = by_pc[pc]
        e[op].add(off); e["n"] += 1; e["sz"].add(sz)

print("total in-range accesses: %d ; distinct PCs: %d" % (total, len(by_pc)))
print("\n=== first 40 accesses (chronological) ===")
for l in first:
    print(l)

print("\n=== by PC (sorted by count) ===")
for pc, e in sorted(by_pc.items(), key=lambda kv: -kv[1]["n"]):
    rd = sorted(e["RD"]); wr = sorted(e["WR"])
    def fmt(s): return "[" + ",".join("0x%x" % x for x in s) + "]" if s else "[]"
    print("pc=0x%s  n=%-5d sz=%s" % (pc, e["n"], sorted(e["sz"])))
    if wr: print("    WR offsets: %s" % fmt(wr))
    if rd: print("    RD offsets: %s" % fmt(rd))
