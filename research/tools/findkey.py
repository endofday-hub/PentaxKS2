"""Find the DEVELOP.MOD key(s) by the KP signature: two adjacent literal-pool pointers whose targets
are 10 bytes apart (Key A, Key B), pointing into the const-string region."""
import sys, struct
m = open(sys.argv[1], 'rb').read()
RAM = 0x40000000
n = len(m)

def at(ram):
    o = ram - RAM
    return m[o:o+10] if 0 <= o <= n - 10 else None

# const/string region where KP keys lived (~0x40a9xxxx); widen a lot
LO, HI = 0x40400000, 0x40f00000
pairs = []
for a in range(0, n - 8, 4):
    w1 = struct.unpack_from('<I', m, a)[0]
    w2 = struct.unpack_from('<I', m, a + 4)[0]
    if LO <= w1 < HI and w2 - w1 == 10:
        ka, kb = at(w1), at(w2)
        if ka and kb:
            pairs.append((RAM + a, w1, w2, ka, kb))

print('adjacent pointer pairs with target gap 10:', len(pairs))
def tidy(b):
    return ' '.join('%02x' % x for x in b)
for ptr, wa, wb, ka, kb in pairs:
    # filter: keys shouldn't be all-zero / all-ascii-text-run; printable ratio heuristic
    printable = sum(32 <= x < 127 for x in ka + kb)
    print('\n pool@%#x  A@%#x  B@%#x   printable=%d/20' % (ptr, wa, wb, printable))
    print('   KeyA: %s' % tidy(ka))
    print('   KeyB: %s' % tidy(kb))
