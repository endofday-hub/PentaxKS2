"""Find ARM code that loads the key pointers (pool slots 0x4077fd38 / 0x4077fd3c) and dump context."""
import sys, struct, re
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM
m = open(sys.argv[1], 'rb').read()
RAM = 0x40000000
SLOTS = {0x4077fd38, 0x4077fd3c}
md = Cs(CS_ARCH_ARM, CS_MODE_ARM); md.detail = True

hits = []
# scan a wide window around the pool, both as instruction stream starting at several alignments
for start in range(0x4077f800 - RAM, 0x4077fd38 - RAM, 4):
    pass
# simpler: disassemble whole function region 0x4077f900..0x4077fe00 at 4-aligned start, collect ldr-to-slot
base = 0x4077f900 - RAM
for ins in md.disasm(m[base:0x4077fe60 - RAM], 0x4077f900):
    if ins.mnemonic.startswith('ldr') and 'pc' in ins.op_str:
        mm = re.search(r'\[pc, #(-?0x[0-9a-f]+|-?\d+)\]', ins.op_str)
        if mm:
            disp = int(mm.group(1), 0)
            ta = ((ins.address + 8) & ~3) + disp
            if ta in SLOTS:
                hits.append(ins.address)
print('LDR of key-pointer slots at:', [hex(h) for h in hits])

# dump the whole function region with resolved pc-loads and bl targets
def dump(lo, hi):
    for ins in md.disasm(m[lo-RAM:hi-RAM], lo):
        extra = ''
        if ins.mnemonic.startswith('ldr') and 'pc' in ins.op_str:
            mm = re.search(r'\[pc, #(-?0x[0-9a-f]+|-?\d+)\]', ins.op_str)
            if mm:
                ta = ((ins.address + 8) & ~3) + int(mm.group(1), 0)
                v = struct.unpack_from('<I', m, ta-RAM)[0] if 0 <= ta-RAM <= len(m)-4 else 0
                extra = '   ; =%#x' % v
        if ins.mnemonic == 'bl':
            extra = '   ; call'
        star = '  <<KEY' if ins.address in hits else ''
        print('  %#010x  %-7s %-26s%s%s' % (ins.address, ins.mnemonic, ins.op_str, extra, star))

if hits:
    lo = (min(hits) - 0x40)
    dump(lo, 0x4077fd38)
