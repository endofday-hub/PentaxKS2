"""Find code that references C:\\%08ld.%03ld via ADR/add-pc, and recover the two format args."""
import sys, struct, re
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB
m = open(sys.argv[1], 'rb').read()
RAM = 0x40000000
FMT = RAM + 0x60cc7b
# sanity: verify string
print('at FMT:', m[0x60cc7b:0x60cc7b+16])

mdA = Cs(CS_ARCH_ARM, CS_MODE_ARM); mdA.detail = True
mdT = Cs(CS_ARCH_ARM, CS_MODE_THUMB); mdT.detail = True

def scan(md, thumb, lo, hi):
    res = []
    for ins in md.disasm(m[lo-RAM:hi-RAM], lo):
        pcrel = None
        if ins.mnemonic in ('adr',):
            mm = re.search(r'#(-?0x[0-9a-f]+|-?\d+)', ins.op_str)
            if mm:
                # capstone already resolves adr to absolute in op_str? often yes
                pass
        # generic: add/sub rd, pc, #imm
        if ins.mnemonic in ('add', 'sub') and (', pc,' in ins.op_str or ins.op_str.endswith(', pc')):
            mm = re.search(r'#(0x[0-9a-f]+|\d+)', ins.op_str)
            if mm:
                imm = int(mm.group(1), 0)
                pcb = (ins.address + (4 if thumb else 8)) & (~3 if not thumb else ~0)
                tgt = pcb + imm if ins.mnemonic == 'add' else pcb - imm
                if tgt == FMT:
                    res.append(ins.address)
        if ins.mnemonic == 'adr':
            # op_str like 'r0, #0x...'; capstone gives target
            mm = re.search(r'#(0x[0-9a-f]+)', ins.op_str)
            if mm and int(mm.group(1), 0) == FMT:
                res.append(ins.address)
    return res

hits = []
for md, th in ((mdA, False), (mdT, True)):
    for lo in (0x40020000, 0x40200000, 0x40400000, 0x40600000, 0x40800000):
        hits += [(h, th) for h in scan(md, th, lo, min(lo + 0x200000, 0x40a00000))]
print('fmt refs:', [(hex(h), 'T' if t else 'A') for h, t in hits])

for a, th in hits:
    md = mdT if th else mdA
    lo = a - 0x40
    print('\n--- context @%#x (%s) ---' % (a, 'THUMB' if th else 'ARM'))
    for ins in md.disasm(m[lo-RAM:a+0x30-RAM], lo):
        extra = ''
        if ins.mnemonic.startswith('ldr') and 'pc' in ins.op_str:
            mm = re.search(r'\[pc, #(-?0x[0-9a-f]+|-?\d+)\]', ins.op_str)
            if mm:
                ta = ((ins.address + (4 if th else 8)) & ~3) + int(mm.group(1), 0)
                v = struct.unpack_from('<I', m, ta-RAM)[0] if 0 <= ta-RAM <= len(m)-4 else 0
                extra = '  ; =%#x' % v
        print('   %#010x %-7s %-22s%s' % (ins.address, ins.mnemonic, ins.op_str, extra))
