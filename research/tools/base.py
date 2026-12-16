"""Recover the RAM load base by intersecting pointer candidates for several known string offsets."""
import sys, struct
from collections import Counter
m = open(sys.argv[1], 'rb').read()
# file offsets of distinctive strings
offs = {
    'fmt_name': 0x60cc7b,
    'ModeSetOperation': 0x60bb80,
    'startup.ttl': 0xb18e9a,
    'SCRIPT_EN_MODE': 0x60c1a4,
    'DevelopersApplication': 0x459ee3,
}
# gather all aligned words that look like a RAM pointer
words = set()
for a in range(0, len(m) - 4, 4):
    w = struct.unpack_from('<I', m, a)[0]
    if 0x40000000 <= w < 0x42000000:
        words.add(w)
print('candidate pointer words:', len(words))
base_sets = {}
for name, o in offs.items():
    bs = {(w - o) for w in words if 0x40000000 <= (w - o) < 0x42000000}
    # keep only "round" bases
    bs = {b for b in bs if b % 0x1000 == 0}
    base_sets[name] = bs
    print(name, 'possible bases:', len(bs))
common = set.intersection(*base_sets.values())
print('bases consistent with ALL strings:', [hex(b) for b in sorted(common)])
