"""The K-S2's per-preset tone curves (fw 1.20, default sliders), computed from the user's own main image with
armlite.py: preset_curves(main) -> {preset id: [R, G, B, Y]}, each 256 x u16 (14 bit).

K-S2 port of kpcurves.py. The curve side uses the KP develop-enum preset ids directly (reversal=6, cross=9,
mono=11) exactly like the KP; only the function/table addresses are re-based to K-S2 fw 1.20.

Confirmed K-S2 addresses (research/FILM-LOOKS.md):
  GENERATOR = 0x4022d914  (KP 0x4032c8dc) -- armlite oracle + dispatch FUN_4022eb04 verified
  REVERSAL  = 0x4022e96c  (KP 0x4032d7bc) -- dispatch type==6 branch verified
  CROSS_TABLES = NOT CONFIRMED. KP 0x4100391c; K-S2 candidate 0x402276bc was REJECTED (zero refs in image).
      The core film look-up (kpfilms/ks2films) does NOT use the cross tone curve -- Cross Processing gets its
      look from the optional Adobe 3D LUT path -- so leaving this unresolved does not block look generation.
"""
import struct

from armlite import Arm

RAM = 0x40000000
GENERATOR, REVERSAL = 0x4022d914, 0x4022e96c
CROSS_TABLES = None                      # unconfirmed on K-S2 (see module docstring)
PARAMS, DST, STACK, END = 0x10000000, 0x10001000, 0x20000000, 0x30000000

# preset id -> (tone slider 1, tone slider 2) as the firmware hands them to the generator at default settings.
# Same develop-enum ids and default sliders as the KP (kpcurves.SLIDERS); K-S2 shares the KP curve pipeline.
SLIDERS = {0: (0, 0), 1: (0, 1), 2: (0, 0), 3: (0, 1), 4: (0, 0), 5: (4, -3), 7: (-4, 4), 8: (2, 3), 10: (0, -4),
           11: (0, 0), 12: (0, 0)}
REVERSAL_ID, CROSS_ID = 6, 9
CROSS_RGB = (1, 0, 2)          # which table each of R, G, B takes at the default cross variant (KP convention)


class Curves:
    def __init__(self, main):
        self.img = main
        self.cpu = Arm()
        self.cpu.map(RAM, bytearray(main))
        for a in (PARAMS, STACK):
            self.cpu.map(a, bytearray(0x10000))

    def run(self, func, s1=0, s2=0):
        cpu = self.cpu
        cpu.write(PARAMS, struct.pack("<IiiiiBxxxI", 0, s1, s2, 0, 0, 0, 0x2000))
        cpu.call(func, (0, DST, PARAMS), sp=STACK + 0xF000, end=END)
        return list(struct.unpack("<256H", cpu.read(DST, 512)))

    def table(self, n):
        if CROSS_TABLES is None:
            raise NotImplementedError("CROSS_TABLES is not confirmed for the K-S2; cross curves unavailable")
        p = struct.unpack_from("<I", self.img, CROSS_TABLES + 4 * n - RAM)[0]
        return struct.unpack_from("<256H", self.img, p - RAM)


def interpolate(t, x):
    """0x4032d264 (KP) t at x >> 6, linear in the low 6 bits, rounding towards zero"""
    i = x >> 6
    if i >= 255:
        return t[255]
    d = (t[i + 1] - t[i]) * (x & 63)
    return (t[i] + (d // 64 if d >= 0 else -(-d // 64))) & 0xFFFF


def preset_curves(main, cross=False):
    """{preset id: [R, G, B, Y]}. cross=True adds the Cross Processing curve (needs CROSS_TABLES, unconfirmed)."""
    c = Curves(main)
    out = {pid: [c.run(GENERATOR, *s)] * 4 for pid, s in SLIDERS.items()}
    out[REVERSAL_ID] = [c.run(REVERSAL)] * 4
    if cross and CROSS_TABLES is not None:
        neutral = c.run(GENERATOR)
        r, g, b = ([interpolate(c.table(n), x) for x in neutral] for n in CROSS_RGB)
        out[CROSS_ID] = [r, g, b, [(77 * x + 150 * y + 29 * z) >> 8 for x, y, z in zip(r, g, b)]]
    return out


if __name__ == "__main__":
    import sys
    img = open(sys.argv[1], "rb").read()
    cur = preset_curves(img)
    for pid in sorted(cur):
        y = cur[pid][3]
        print("preset %2d  Y[0,16,32,64,128,255] = %s" % (pid, [y[i] for i in (0, 16, 32, 64, 128, 255)]))
