"""Find who formats C:\\%08ld.%03ld and recover the two constants (EXIF model id, project number)."""
import sys, struct, re
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB

m = open(sys.argv[1], 'rb').read()
RAM = 0x40000000
FMT = 0x60cc7b                      # file offset of "C:\%08ld.%03ld"
fmt_ram = RAM + FMT
print('format string @ RAM %#x' % fmt_ram)

# find 4-byte little-endian pointers to the format string (literal pool entries)
ptrs = [a for a in range(0, len(m) - 4) if struct.unpack_from('<I', m, a)[0] == fmt_ram]
print('literal pointers to it:', [hex(RAM + a) for a in ptrs])

mdA = Cs(CS_ARCH_ARM, CS_MODE_ARM)
mdT = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
for md in (mdA, mdT):
    md.detail = True

def disasm_window(off, mode_thumb, back=0x120, fwd=0x40):
    md = mdT if mode_thumb else mdA
    start = (off - back) & ~1
    code = m[start:off + fwd]
    out = []
    for ins in md.disasm(code, RAM + start):
        out.append(ins)
    return out

# For each literal pool pointer, the code that loads it is a bit before. Scan both ARM and Thumb
# and look for the nearest preceding region that LDRs this pointer, then dump context.
for p in ptrs:
    pr = RAM + p
    print('\n===== literal pool entry @ %#x -> fmt' % pr)
    # Find LDR (pc-relative) instructions in a 0x400 window before the pool that resolve to this pool addr
    for thumb in (False, True):
        md = mdT if thumb else mdA
        base = (p - 0x400) & ~1
        found = []
        for ins in md.disasm(m[base:p + 8], RAM + base):
            for op in ins.operands:
                pass
            if ins.mnemonic.startswith('ldr') and '[pc' in ins.op_str:
                # compute pc-relative target
                mnem = ins.op_str
                mm = re.search(r'#(-?0x[0-9a-f]+|-?\d+)', mnem.split('[pc')[1])
                if mm:
                    disp = int(mm.group(1), 0)
                    pcbase = (ins.address + (4 if thumb else 8)) & ~3
                    tgt = pcbase + disp
                    if tgt == pr:
                        found.append(ins.address)
        if found:
            print('  %s LDR of fmt at:' % ('THUMB' if thumb else 'ARM'), [hex(x) for x in found])
            # disassemble a window around first such load
            a0 = found[0]
            off0 = a0 - RAM
            print('  --- context (%s) ---' % ('THUMB' if thumb else 'ARM'))
            base2 = (off0 - 0x60) & ~1
            for ins in md.disasm(m[base2:off0 + 0x60], RAM + base2):
                mark = '  <<' if ins.address == a0 else ''
                print('    %#010x  %-8s %s%s' % (ins.address, ins.mnemonic, ins.op_str, mark))
