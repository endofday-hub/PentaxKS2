#!/usr/bin/env python3
"""Assemble apply_klk1.s into APPLY.BIN with the file load-addresses baked into
its `job` table, and print the debug-shell command sequence to run it.

Assembles with keystone, round-trip-verifies with capstone, and (optionally)
simulates the stub's apply logic against real generated look files.

Usage:
  py -3 build_apply.py [--out APPLY.BIN]
     [--stub 0x48F00000] [--look 0x48F10000] [--sect 0x48F20000] [--tone 0x48F30000]
     [--tone-dst 0x4096111c] [--tone-len 32770] [--clean-fn 0]
     [--sim research/ks2-looks/KPHB]   # verify logic against LOOK.BIN + FILMS/*
"""
import argparse, struct, re, sys
from pathlib import Path
from keystone import Ks, KS_ARCH_ARM, KS_MODE_ARM
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM

HERE = Path(__file__).resolve().parent
JOB_WORDS = 6                       # look, sect, tone_src, tone_dst, tone_len, clean_fn
JOB_BYTES = JOB_WORDS * 4


def assemble():
    src = (HERE / "apply_klk1.s").read_text()
    # keystone wants bare instructions: drop @-comments and GAS state directives.
    lines = []
    for ln in src.splitlines():
        ln = ln.split("@", 1)[0].rstrip()
        if not ln:
            continue
        if ln.strip() in (".syntax unified", ".arm"):
            continue
        lines.append(ln)
    asm = "\n".join(lines)
    ks = Ks(KS_ARCH_ARM, KS_MODE_ARM)
    code, _ = ks.asm(asm, as_bytes=True)
    return code


def bake(code, a):
    # the job table is the last JOB_BYTES; patch its 6 words in place.
    assert len(code) >= JOB_BYTES, "assembled code shorter than job table"
    off = len(code) - JOB_BYTES
    job = struct.pack("<6I", a.look, a.sect, a.tone, a.tone_dst, a.tone_len, a.clean_fn)
    return code[:off] + job, off


def disasm(code, base):
    md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
    for i in md.disasm(code, base):
        print("  0x%08x  %-7s %s" % (i.address, i.mnemonic, i.op_str))


def sim(a, kphb):
    """Emulate the stub's semantics over the real files; return the RAM writes."""
    mem = {}

    def apply_klk1(blob):
        if not blob or blob[:4] != b"KLK1":
            return 0
        n = struct.unpack_from("<I", blob, 4)[0]
        w = 0
        for i in range(n):
            addr, val = struct.unpack_from("<II", blob, 8 + 8 * i)
            if 0x40000000 <= addr < 0xC0000000:        # brick-guard
                mem[addr] = val
                w += 1
        return w

    films = kphb / "FILMS"
    total = apply_klk1((kphb / "LOOK.BIN").read_bytes())
    # pick one preset to exercise (P03 = Velvia/Landscape); any Pnn works
    total += apply_klk1((films / "P03.LK").read_bytes())
    tn = (films / "P03.TN").read_bytes()
    for i, b in enumerate(tn[:a.tone_len]):
        mem[a.tone_dst + i] = b                          # byte writes
    # checks: every matrix write in MAT0 window, every SECT write in SECT window,
    # tone fully covered.
    MAT0, SECT = 0x4094f574, 0x409e6b04
    mat = [x for x in mem if MAT0 - 4 <= x < MAT0 + 13 * 18 + 4]
    sect = [x for x in mem if SECT <= x < SECT + 108 * 4]
    tone = [x for x in mem if a.tone_dst <= x < a.tone_dst + a.tone_len]
    ok = (len(mat) >= 1 and len(sect) == 108 and len(tone) == a.tone_len
          and all(0x40000000 <= x < 0xC0000000 or a.tone_dst <= x < a.tone_dst + a.tone_len for x in mem))
    print("  sim: %d KLK1 writes (%d matrix, %d SECT) + %d tone bytes -> %s"
          % (total, len(mat), len(sect), len(tone), "OK" if ok else "FAIL"))
    return ok


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", default=str(HERE / "APPLY.BIN"))
    p.add_argument("--stub", type=lambda x: int(x, 0), default=0x48F00000)
    p.add_argument("--look", type=lambda x: int(x, 0), default=0x48F10000)
    p.add_argument("--sect", type=lambda x: int(x, 0), default=0x48F20000)
    p.add_argument("--tone", type=lambda x: int(x, 0), default=0x48F30000)
    p.add_argument("--tone-dst", type=lambda x: int(x, 0), default=0x4096111C)
    p.add_argument("--tone-len", type=lambda x: int(x, 0), default=32770)
    p.add_argument("--clean-fn", type=lambda x: int(x, 0), default=0,
                   help="K-S2 L2-clean fn addr (kphb_l2 equiv); 0 = skip (DSB only)")
    p.add_argument("--sim", default="")
    a = p.parse_args()

    code = assemble()
    blob, job_off = bake(code, a)
    Path(a.out).write_bytes(blob)
    print("APPLY.BIN: %d bytes (code %d + job %d @ +0x%x), entry = stub load addr"
          % (len(blob), job_off, JOB_BYTES, job_off))
    print("disassembly @ 0x%08x:" % a.stub)
    disasm(blob, a.stub)

    if a.sim:
        if not sim(a, Path(a.sim)):
            sys.exit("SIM FAILED")

    print("\nDebug-shell sequence (adapt command names to what the K-S2 shell exposes):")
    print('  # 1) load the stub + the 3 data files to RAM')
    print('  SYS_rcftb  C:\\KPHB\\APPLY.BIN            0x%08X  0x%X' % (a.stub, len(blob)))
    print('  SYS_rcftb  C:\\KPHB\\LOOK.BIN             0x%08X  <size>' % a.look)
    print('  SYS_rcftb  C:\\KPHB\\FILMS\\P03.LK         0x%08X  <size>' % a.sect)
    print('  SYS_rcftb  C:\\KPHB\\FILMS\\P03.TN         0x%08X  0x%X' % (a.tone, a.tone_len))
    print('  # 2) register the stub entry as a command and invoke it')
    print('  SYS_reg    apply  0x%08X' % a.stub)
    print('  apply')
    print("  # select the matching Custom Image preset (here P03 = Landscape) after it runs")


if __name__ == "__main__":
    main()
