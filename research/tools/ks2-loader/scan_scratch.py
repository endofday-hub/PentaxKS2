#!/usr/bin/env python3
"""Is kphb_go (0x48f00000) free DDR scratch on K-S2?
Scan the main image for 32-bit LE literals pointing into high DDR (above the
16MiB image), histogram them, and report what the firmware references near
0x48f00000. A region with zero literal refs is a strong 'free scratch' signal.
"""
import struct, sys, collections

BASE = 0x40000000
IMG_END = 0x41000000  # 16 MiB image
img = open(sys.argv[1], "rb").read()
assert len(img) == 0x1000000

# every 4-byte LE word that looks like a high-DDR pointer (0x41000000..0x50000000)
hits = collections.Counter()
examples = {}
for off in range(0, len(img) - 3):
    v = struct.unpack_from("<I", img, off)[0]
    if IMG_END <= v < 0x50000000:
        bucket = v & 0xFFF00000  # 1MiB-aligned bucket
        hits[bucket] += 1
        examples.setdefault(v, BASE + off)

print("High-DDR literal references by 1MiB bucket (0x41000000..0x50000000):")
for bucket in sorted(hits):
    print("  0x%08x : %4d refs" % (bucket, hits[bucket]))

print("\nAny literal in 0x48000000..0x49000000 (kphb_go neighborhood)?")
near = sorted(v for v in examples if 0x48000000 <= v < 0x49000000)
if not near:
    print("  NONE — 0x48xxxxxx is unreferenced by any firmware literal.")
else:
    for v in near:
        print("  0x%08x (literal at image 0x%08x)" % (v, examples[v]))

print("\nExact 0x48f00000 refs: %d" % sum(1 for v in examples if v == 0x48f00000))

# highest referenced DDR address = top of what firmware actively uses
if examples:
    top = max(examples)
    print("Highest referenced DDR literal: 0x%08x" % top)
