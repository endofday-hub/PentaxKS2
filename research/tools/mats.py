"""Find Q2.13 3x3 colour matrices (each row sums to 8192, diagonal dominant) in a firmware main image."""
import sys, struct
m = open(sys.argv[1], 'rb').read()
RAM = 0x40000000
hits = []
for a in range(0, len(m) - 18, 2):
    q = struct.unpack_from('<9h', m, a)
    if all(sum(q[3*r:3*r+3]) == 8192 for r in range(3)) and all(q[4*r] > 4096 for r in range(3)) \
            and q != (8192, 0, 0, 0, 8192, 0, 0, 0, 8192):
        hits.append((a, q))
print('matrix hits:', len(hits))
# group into runs (table entries close together)
runs, cur = [], [hits[0]] if hits else []
for h in hits[1:]:
    if h[0] - cur[-1][0] <= 64:
        cur.append(h)
    else:
        runs.append(cur); cur = [h]
if cur: runs.append(cur)
runs.sort(key=len, reverse=True)
for r in runs[:6]:
    stride = sorted({b[0] - a[0] for a, b in zip(r, r[1:])})
    print('\nrun of %d @RAM %#x  strides %s' % (len(r), RAM + r[0][0], stride[:4]))
    for a, q in r[:14]:
        print('  %#x  %s' % (RAM + a, q))
