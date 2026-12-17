"""Film looks for the Pentax K-S2 (fw 1.20): one film per Custom Image preset. K-S2 port of kpfilms.py.

Usage: python3 ks2films.py OUTDIR [--pack filmpack.bin] [--main ks2_main.bin] [--sets BASE1,BASE2] [--no-mono]
Writes OUTDIR/KPHB/LOOK.BIN, OUTDIR/KPHB/FILMS/Pnn.LK + Pnn.TN per film preset, STOCK.LK + STOCK.TN and
FILMS.TXT (the mapping). Monochrome (preset 11) gets a black-and-white print look (--no-mono keeps it stock).

--pack   the Sigma film pack (sigma-dp2m-cfw/data/filmpack.bin, MIT) -- model-independent; the SAME file the KP
         build uses. Without it only the Monochrome + STOCK files are written (the firmware-side is still proven).

K-S2 vs KP differences wired in here (research/FILM-LOOKS.md):
  * addresses re-based: MAT0 0x4094f574, SECT 0x409e6b04, TONE 0x4096111c (all confirmed byte/struct-verified).
  * SLOT (preset -> MAT0 matrix index) re-derived from the K-S2 CI descriptor builder, paired BY NAME across the
    two K-S2 CI enums (name-table enum for matrices vs KP develop enum for curves). Flat (KP preset 10) is dropped:
    the K-S2 has no Flat Custom Image.
  * SETS: the KP RAM blending structs (0x41056928/998) are NOT at those addresses on the K-S2 (verified zero on the
    emulator) and the exact K-S2 base could not be confirmed -- its access only happens in the develop pipeline,
    which the emulator never reaches. So the .LK files carry the confirmed SECT sector coefficients only; SETS
    blending words are emitted ONLY if you pass --sets BASE1,BASE2 (candidate 0x41060000,0x41060070 -- UNVERIFIED).
  * CROSS_TABLES unconfirmed, but the core film set never uses the cross tone curve (Cross Processing takes the
    optional Adobe 3D LUT path), so it is not needed here.
"""
import struct, sys
from pathlib import Path

import ks2curves

HERE = Path(__file__).resolve().parent
PACK = HERE.parents[1] / "sigma-dp2m-cfw/data/filmpack.bin"   # or --pack
MAIN = HERE.parents[1] / "ks2_main.bin"                        # or --main

REV = ["Velvia 100", "Provia 100F", "Ektachrome 100", "Kodachrome 64"]
NEG = ["Portra 160", "Portra 400", "Portra 800", "Portra 800 +1", "Portra 800 +2", "Gold 200", "UltraMax 400",
       "Ektar 100", "Verita 200D", "Vision3 50D", "Vision3 250D", "Vision3 200T", "Vision3 500T", "Pro 400H",
       "Superia X-TRA", "Fujicolor C200"]
PAPER = ["Endura Premier", "Ektacolor Edge", "Supra Endura", "Portra Endura", "Crystal Archive", "Kodak 2383",
         "Kodak 2393", "Ultra Endura"]
# develop-enum preset ids (same as the KP curve pipeline); the K-S2 has no Flat, so preset 10 is unused here.
PRESET = {0: "Natural", 1: "Bright", 2: "Portrait", 3: "Landscape", 4: "Vibrant", 5: "Muted", 6: "Reversal Film",
          7: "Bleach Bypass", 8: "Radiant", 9: "Cross Processing", 11: "Monochrome"}
# preset id (develop enum) -> K-S2 ROM matrix entry (MAT0 index), paired by name with the CI descriptor builder:
#   Natural->2 Bright->3 Portrait->4 Landscape->5 Vibrant->6 Muted->7 Reversal->9 BleachBypass->8 Radiant->12
#   Cross->11 Monochrome->10  (Flat has no K-S2 slot and is omitted)
SLOT = {0: 2, 1: 3, 2: 4, 3: 5, 4: 6, 5: 7, 6: 9, 7: 8, 8: 12, 9: 11, 11: 10}

# preset id -> (film, paper or None = the pack's default paper for that negative). Flat (KP preset 10) dropped.
FILMS = {1: ("Gold 200", None), 2: ("Portra 400", None), 3: ("Velvia 100", None), 5: ("Pro 400H", None),
         6: ("Kodachrome 64", None), 7: ("Vision3 500T", "Kodak 2383"), 8: ("Ektar 100", None)}

# Black-and-white film print for Monochrome (preset 11): a classic contrasty Tri-X look (see kpfilms.py notes).
MONO = {"name": "Tri-X 400 (D-76, CI 0.62) / grade 3 paper", "fog": 0.30, "ci": 0.62, "toe": 0.13, "grey": 1.07,
        "paper_dmax": 2.05, "paper_r": 0.90, "print_grey": 0.80}
MONO_PRESET = 11

RAM = 0x40000000
MAT0 = 0x4094f574          # K-S2 Custom Image look-matrix array (13 x Q2.13 3x3, 18-byte stride) -- confirmed
SECT = 0x409e6b04          # K-S2 108-i32 sector coefficients (YCbCr + hue-rotation) -- struct-verified
TONE = 0x4096111c          # K-S2 16385-entry u16 remap LUT -- verified
N = 16385
IDENT = [1024, 0, 0, 0, 1024, 0, 0, 0, 1024]
MCB_AB = (0x512, 0x2ED)
QUAD_SECTORS = [(1, 2, 3), (4, 5, 6), (7, 8, 9), (10, 11, 0)]
# SETS tail pointers are KP-specific (into the KP SECT rodata); the K-S2 equivalents are unknown. They are only
# used when --sets is given. Left None so that path fails loudly rather than writing KP addresses to the K-S2.
TAIL_FILM = None           # KP: [0x0, 0x40B9D650, 0x40B9D600, 0x40B9D600]
TAIL_STOCK = None          # KP: [0x20, 0x40B9D628, 0x40B9D634, 0x40B9D640]


def pack_recipes(path):
    d = path.read_bytes()
    assert d[:4] == b"D2MP"
    p = 32 + 4 * 9 * 2 + 108 * 2
    neg_default = d[p:p + 16]
    p += 16 + 256 + 768
    rec = 18 + 216 + 216 + 4096 * 2 + 4131 * 2 + 4
    out = {}
    for i in range(132):
        r = p + i * rec
        cm = struct.unpack_from(">9h", d, r)
        mc = struct.unpack_from(">108h", d, r + 18)
        lut = d[r + 18 + 432:r + 18 + 432 + 4096]
        l3 = d[r + 18 + 432 + 2 * 4096:r + 18 + 432 + 2 * 4096 + 4131]
        out[i] = (cm, mc, lut, l3)
    return out, neg_default


def recipe_index(film, paper, neg_default):
    if film in REV:
        return REV.index(film)
    n = NEG.index(film)
    p = neg_default[n] if paper is None else PAPER.index(paper)
    return 4 + n * 8 + p


def words_of(blob_by_addr):
    return b"KLK1" + struct.pack("<I", len(blob_by_addr)) + b"".join(struct.pack("<II", a, v & 0xFFFFFFFF)
                                                                    for a, v in blob_by_addr)


def matrix_q13(cm):
    rows = []
    for r in range(3):
        row = cm[3 * r:3 * r + 3]
        s = sum(row)
        q = [round(x / s * 8192) for x in row]
        q[r] += 8192 - sum(q)
        rows += q
    return rows


def film_W(cm, lut):
    """the recipe's JPEG curve: W(k) = lut(g k 0.18/32) * 64.25 (k = 32 is scene grey), 14-bit, monotone"""
    g = sum(cm) / 3 / 1024

    def L(x):
        pos = x * 2048
        if pos <= 0: return lut[0]
        if pos >= 4095: return lut[4095]
        i = int(pos); f = pos - i
        return lut[i] * (1 - f) + lut[i + 1] * f

    return [L(g * k * 0.18 / 32) * 64.25 for k in range(256)], g


def bw_print(m=MONO):
    """W(k) for a black-and-white negative printed on graded paper (MONO), k = 32 is scene grey, 14-bit"""
    import math
    fog, ci, toe = m["fog"], m["ci"], m["toe"]
    sp = lambda u: u if u > 30 else math.log1p(math.exp(u))
    x0 = -toe * math.log(math.expm1(0.10 / (ci * toe)))

    def neg(x):
        return fog + ci * toe * sp((x - x0) / toe)
    logit = lambda f: math.log(f / (1 - f))
    dmax = m["paper_dmax"]
    w = m["paper_r"] / (logit(0.9) - logit(0.04 / dmax))

    def paper(y):
        u = y / w
        return dmax / (1 + math.exp(-u)) if u > -700 else 0.0
    lo, hi = -10.0, 10.0
    for _ in range(100):
        P = (lo + hi) / 2
        if paper(P - neg(m["grey"])) < m["print_grey"]: lo = P
        else: hi = P
    rmin = 10 ** -dmax

    def srgb(v):
        return 12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055

    W = []
    for k in range(256):
        x = m["grey"] + math.log10(k / 32) if k else -20.0
        rho = (10 ** -paper(P - neg(x)) - rmin) / (1 - rmin)
        W.append(srgb(max(0.0, rho)) * 255 * 64.25)
    return W


def tone_table(W, curve):
    """T with T[C(k)] = W(k): the develop pass builds its LUT as T[C(k)] >> 6, C = the preset's own curve"""
    W = [min(16383.0, v) for v in W]
    for k in range(1, 256): W[k] = max(W[k], W[k - 1])
    C = list(curve)
    for k in range(1, 256): C[k] = max(C[k], C[k - 1])
    T, k = [], 0
    for x in range(N):
        while k < 254 and C[k + 1] <= x: k += 1
        lo, hi = C[k], C[k + 1]
        if x >= C[255]: v = W[255]
        elif hi == lo: v = W[k]
        else: v = W[k] + (W[k + 1] - W[k]) * (x - lo) / (hi - lo)
        T.append(min(16383, max(0, round(v))))
    return T, W


def _sets_words(S, mcb, mcid, tail):
    out = [(S + 4 + 4 * i, v) for i, v in enumerate(mcb)]
    out += [(S + 0x44 + 4 * w, int.from_bytes(bytes(mcid[4 * w:4 * w + 4]), "little")) for w in range(5)]
    out += [(S + 0x60 + 4 * w, v) for w, v in enumerate(tail)]
    return out


def mc_words(mc, stock_sectors, sets=()):
    """SECT sector coefficients (confirmed) + optional SETS blending words (only if sets bases given)."""
    out = []
    if sets:
        if TAIL_FILM is None:
            raise SystemExit("--sets needs K-S2 TAIL_FILM pointers, which are unconfirmed; refusing to write KP addrs")
        mcb = []
        for q in range(4): mcb += [MCB_AB[0], MCB_AB[1], 0, 0]
        mcid = []
        for q in range(4): mcid += list(QUAD_SECTORS[q]) + [QUAD_SECTORS[q][2]] * 2
        for S in sets:
            out += _sets_words(S, mcb, mcid, TAIL_FILM)
    out += [(SECT + 4 * i, v) for i, v in enumerate(mc if mc else stock_sectors)]
    return out


def stock_words(stock_sectors, sets=()):
    out = []
    if sets:
        if TAIL_STOCK is None:
            raise SystemExit("--sets needs K-S2 TAIL_STOCK pointers, which are unconfirmed")
        for S in sets:
            out += [(S + 4 + 4 * i, 0) for i in range(16)]
            out += [(S + 0x44 + 4 * w, 0) for w in range(5)]
            out += [(S + 0x60 + 4 * w, v) for w, v in enumerate(TAIL_STOCK)]
    out += [(SECT + 4 * i, v) for i, v in enumerate(stock_sectors)]
    return out


def main(argv=None):
    a = sys.argv[1:] if argv is None else [str(x) for x in argv]
    outdir = Path(a[0])
    pack = Path(a[a.index("--pack") + 1]) if "--pack" in a else (PACK if PACK.is_file() else None)
    main_bin = Path(a[a.index("--main") + 1]) if "--main" in a else MAIN
    sets = tuple(int(x, 0) for x in a[a.index("--sets") + 1].split(",")) if "--sets" in a else ()
    mono = "--no-mono" not in a
    img = main_bin.read_bytes()
    curves = ks2curves.preset_curves(img)
    stock_sectors = list(struct.unpack_from("<108i", img, SECT - RAM))
    stock_tone = img[TONE - RAM:TONE - RAM + 2 * N]

    k = outdir / "KPHB"
    (k / "FILMS").mkdir(parents=True, exist_ok=True)
    maxidx = max(SLOT.values())
    lo, hi = MAT0 & ~3, (MAT0 + (maxidx + 1) * 18 + 3) & ~3
    region = bytearray(img[lo - RAM:hi - RAM])
    txt = ["K-S2 film looks (Custom Image preset -> film). Shadow Correction must stay on. Select the preset after boot.",
           "Presets not listed stay stock. RAM only: without the card files the camera is stock.",
           ("SETS blending omitted (K-S2 base unconfirmed): matrix + tone + SECT sectors only." if not sets
            else f"SETS blending written to {[hex(s) for s in sets]} (UNVERIFIED)."), ""]
    recipes = neg_default = None
    if pack and pack.is_file():
        recipes, neg_default = pack_recipes(pack)
    else:
        txt.append("(No film pack supplied: film presets skipped; Monochrome + STOCK written. "
                   "Pass --pack sigma-dp2m-cfw/data/filmpack.bin for the full set.)")
        print("no film pack: writing Monochrome + STOCK only (firmware-side still validated)")

    if recipes is not None:
        for pid, (film, paper) in sorted(FILMS.items()):
            idx = recipe_index(film, paper, neg_default)
            cm, mc, lut, l3 = recipes[idx]
            q = matrix_q13(cm)
            struct.pack_into("<9h", region, MAT0 + 18 * SLOT[pid] - lo, *q)
            r, g, b, y = curves[pid]
            assert r == g == b == y, f"preset {pid}: channel curves differ"
            W, gain = film_W(cm, lut)
            T, W = tone_table(W, g)
            (k / "FILMS" / f"P{pid:02d}.TN").write_bytes(struct.pack(f"<{N}H", *T))
            (k / "FILMS" / f"P{pid:02d}.LK").write_bytes(words_of(mc_words(list(mc), stock_sectors, sets)))
            paper_name = "" if film in REV else f" / {PAPER[idx - 4 - NEG.index(film) * 8]}"
            w8 = [round(W[i]) >> 6 for i in (0, 16, 32, 64, 128, 255)]
            line = (f"{PRESET[pid]:14s} -> {film}{paper_name}  (recipe {idx}, gain {gain:.3f}, "
                    f"8-bit at k 0/16/32/64/128/255 = {w8})")
            txt.append(line)
            print(line)

    if mono:
        r, g, b, y = curves[MONO_PRESET]
        assert r == g == b == y, "Monochrome: channel curves differ"
        T, W = tone_table(bw_print(), g)
        Ts = struct.unpack(f"<{N}H", stock_tone)
        (k / "FILMS" / f"P{MONO_PRESET:02d}.TN").write_bytes(struct.pack(f"<{N}H", *T))
        (k / "FILMS" / f"P{MONO_PRESET:02d}.LK").write_bytes(words_of(stock_words(stock_sectors, sets)))
        ks = (0, 1, 4, 8, 16, 32, 64, 128, 255)
        line = (f"{PRESET[MONO_PRESET]:14s} -> {MONO['name']}  (tone only; 8-bit at k {'/'.join(map(str, ks))} = "
                f"{[round(W[i]) >> 6 for i in ks]}, stock {[min(255, Ts[min(g[i], N - 1)] >> 6) for i in ks]}). "
                f"Filter Effect (Yellow, Orange, Red) still sets the film's colour response.")
        txt.append(line)
        print(line)

    boot = [(lo + i, int.from_bytes(region[i:i + 4], "little")) for i in range(0, len(region), 4)
            if region[i:i + 4] != img[lo - RAM + i:lo - RAM + i + 4]]
    (k / "LOOK.BIN").write_bytes(words_of(boot))
    (k / "FILMS" / "STOCK.LK").write_bytes(words_of(stock_words(stock_sectors, sets)))
    (k / "FILMS" / "STOCK.TN").write_bytes(stock_tone)
    (k / "FILMS.TXT").write_text("\r\n".join(txt) + "\r\n")
    print(f"LOOK.BIN: {len(boot)} words (matrix window {lo:#x}..{hi:#x})")


if __name__ == "__main__":
    main()
