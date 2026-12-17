#!/usr/bin/env python3
"""Disassemble a function in ks2_main.bin (flat VA 0x40000000 = file off 0).
Resolves PC-relative literal loads to the constant/pointer they fetch, and
annotates bl/b targets. ARM by default; pass 't' as 3rd arg for Thumb.
Usage: py -3 dis.py <hexVA> <nbytes> [t]
"""
import struct, sys
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB

BASE = 0x40000000
import os
img = open(os.environ.get("KS2_BIN", "research/ks2_main.bin"), "rb").read()
va = int(sys.argv[1], 16)
n = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0x100
thumb = len(sys.argv) > 3 and sys.argv[3] == "t"

md = Cs(CS_ARCH_ARM, CS_MODE_THUMB if thumb else CS_MODE_ARM)
md.detail = False


def w32(a):
    o = a - BASE
    return struct.unpack_from("<I", img, o)[0] if 0 <= o <= len(img) - 4 else None


def cstr(a, m=40):
    o = a - BASE
    if not (0 <= o < len(img)):
        return None
    e = img.find(b"\x00", o)
    s = img[o:e]
    if s and all(9 <= b < 127 for b in s[:m]):
        return s[:m].decode("latin1")
    return None


code = img[va - BASE: va - BASE + n]
for insn in md.disasm(code, va):
    note = ""
    op = insn.op_str
    # literal pool: ldr rX, [pc, #imm]
    if insn.mnemonic.startswith("ldr") and "[pc" in op:
        try:
            imm = int(op.split("#")[1].rstrip("]"), 0)
        except Exception:
            imm = None
        if imm is not None:
            pool = (insn.address + (4 if thumb else 8) & ~3) + imm
            pool = ((insn.address + (4 if thumb else 8)) & ~3) + imm
            val = w32(pool)
            if val is not None:
                note = "  ; =0x%08x" % val
                s = cstr(val)
                if s:
                    note += " %r" % s
    elif insn.mnemonic in ("bl", "blx", "b", "bx") and op.startswith("#0x"):
        note = "  ; -> %s" % op
    print("0x%08x  %-8s %s%s" % (insn.address, insn.mnemonic, op, note))
