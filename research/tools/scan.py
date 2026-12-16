import sys, re
sys.path.insert(0, sys.argv[1])
import kpsets, kpfilms
d = open(sys.argv[2], 'rb').read()
p = 0x200
imgs = []
while True:
    try:
        out, q = kpsets.decompress(d, p)
    except Exception as e:
        print('stop @%#x: %s' % (p, e)); break
    print('stream %#x..%#x -> %d bytes' % (p, q, len(out)))
    imgs.append(out)
    while q < len(d) and d[q] == 0:
        q += 1
    if q >= len(d):
        break
    p = q
    if len(imgs) > 6:
        break
print('KP RAM base used by kpfilms:', hex(kpfilms.RAM))
open(sys.argv[3], 'wb').write(imgs[0])
keys = [b'DEVELOP.MOD', b'.581', b'SCRIPT_EN_MODE', b'DEBUG_MODE', b'SYS_rcftb',
        b'SYS_rcf', b'SYS_mm', b'startup.ttl', b'sendln', b'mpause', b'OPEN_DEBUG_MENU',
        b'ModeSet', b'TEST MODE', b'DebugMode', b'Bleach', b'Cross Process',
        b'CustomImage', b'REALOS', b'Milbeaut', b'K-S2', b'Clarity', b'DevelopersApplication']
for i, im in enumerate(imgs):
    for k in keys:
        hits = [h.start() for h in re.finditer(re.escape(k), im)]
        if hits:
            ctx = re.sub(rb'[^ -~]', b'.', im[max(0, hits[0]-20):hits[0]+44]).decode()
            print('img%d %-22s x%-3d @%#x  %s' % (i, k.decode(), len(hits), hits[0], ctx))
