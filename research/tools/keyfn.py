"""Confirm the key pool at 0x4077fd38 belongs to a real validator: find code that LDRs those pool
words and calls a memcmp-like routine with length 10."""
import sys, struct, re
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM
m = open(sys.argv[1], 'rb').read()
RAM = 0x40000000
POOL = 0x4077fd38          # holds ptrA, ptrB (10 apart) and likely nearby consts
md = Cs(CS_ARCH_ARM, CS_MODE_ARM); md.detail = True

# dump the pool words
po = POOL - RAM
print('pool words @ %#x:' % POOL)
for i in range(-4, 8):
    w = struct.unpack_from('<I', m, po + i*4)[0]
    print('  %#010x: %08x' % (POOL + i*4, w))

# disassemble the function body just before the pool (ARM literal pools sit at function end)
start = po - 0x160
print('\n--- ARM disasm up to the pool ---')
for ins in md.disasm(m[start:po + 4], RAM + start):
    tgt = ''
    if ins.mnemonic.startswith('ldr') and 'pc' in ins.op_str:
        mm = re.search(r'\[pc, #(-?0x[0-9a-f]+|-?\d+)\]', ins.op_str)
        if mm:
            disp = int(mm.group(1), 0)
            pcbase = (ins.address + 8) & ~3
            ta = pcbase + disp
            val = struct.unpack_from('<I', m, ta - RAM)[0] if 0 <= ta-RAM <= len(m)-4 else 0
            tgt = '   ; =[%#x]=%#x' % (ta, val)
    print('  %#010x  %-7s %s%s' % (ins.address, ins.mnemonic, ins.op_str, tgt))
