import sys, re, struct
sys.path.insert(0, sys.argv[1])
import kpsets
d = open(sys.argv[2],'rb').read()
p=0x200; segs=[]
# decompress all consecutive streams
while p < len(d)-2:
    try:
        r = kpsets.decompress(d, p)
    except Exception as e:
        print('fail at', hex(p), e); break
    print('stream @%#x ->' % p, [type(x).__name__ for x in r] if isinstance(r,tuple) else type(r), )
    out = r[0]; print('  out len', len(out), 'meta', r[1:] )
    segs.append(out)
    break
open(sys.argv[3],'wb').write(segs[0])
