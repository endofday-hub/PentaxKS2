#!/usr/bin/env python3
"""Stage a ready-to-copy SD-card tree for the launcher-free film-look test:
builds APPLY.BIN, lays out KPHB/ + script/startup.ttl with REAL file sizes baked
into the SYS_rcftb lines, and writes a short on-card runbook.

Output (default): research/ks2-looks/CARD-SETUP/  (copy its contents to the SD root)
  KPHB/APPLY.BIN, KPHB/LOOK.BIN, KPHB/FILMS/*.{LK,TN}
  script/startup.ttl
  README.txt

Usage: py -3 stage_card.py [--preset 3] [--looks <KPHB dir>] [--out <card dir>]
       [--clean-fn 0]   # K-S2 L2-clean addr once identified (kphb_l2 equiv)

NOTE: KPHB look files are firmware-derived -> the card tree is NOT committed
(it lands under the gitignored research/ks2-looks/). Re-run this to regenerate.
"""
import argparse, shutil, struct, sys
from pathlib import Path
from types import SimpleNamespace

import build_apply  # reuse assemble()/bake(); same dir

HERE = Path(__file__).resolve().parent
LOOKS = HERE.parents[1] / "ks2-looks" / "KPHB"           # research/ks2-looks/KPHB

# preset id (develop enum) -> film, for the on-card README
FILM = {1: "Gold 200 (Bright)", 2: "Portra 400 (Portrait)", 3: "Velvia 100 (Landscape)",
        5: "Pro 400H (Muted)", 6: "Kodachrome 64 (Reversal Film)", 7: "Vision3 500T (Bleach Bypass)",
        8: "Ektar 100 (Radiant)", 11: "Tri-X 400 mono (Monochrome)"}
# develop-enum preset -> the Custom Image to SELECT on the camera after apply
CI_NAME = {1: "Bright", 2: "Portrait", 3: "Landscape", 5: "Muted", 6: "Reversal Film",
           7: "Bleach Bypass", 8: "Radiant", 11: "Monochrome"}

STUB, LOOK_A, SECT_A, TONE_A = 0x48F00000, 0x48F10000, 0x48F20000, 0x48F30000
TONE_DST, TONE_LEN = 0x4096111C, 32770


def startup_ttl(pid, sz):
    L = []
    L.append(f"; K-S2 film-look apply test -- preset P{pid:02d} = {FILM.get(pid, '?')}")
    L.append("; RAM only: power-cycle reverts everything. Firmware MUST be 1.20.")
    L.append("; IMPORTANT: SYS_rcftb / SYS_reg are KP-derived names. PROBE the K-S2 shell")
    L.append(";   first (see README). If the shell uses other command names, edit these lines.")
    L.append("")
    L.append(f'sendln "SYS_rcftb C:\\KPHB\\APPLY.BIN        0x{STUB:08X} 0x{sz["apply"]:X}"')
    L.append("mpause 50")
    L.append(f'sendln "SYS_rcftb C:\\KPHB\\LOOK.BIN         0x{LOOK_A:08X} 0x{sz["look"]:X}"')
    L.append(f'sendln "SYS_rcftb C:\\KPHB\\FILMS\\P{pid:02d}.LK     0x{SECT_A:08X} 0x{sz["lk"]:X}"')
    L.append(f'sendln "SYS_rcftb C:\\KPHB\\FILMS\\P{pid:02d}.TN     0x{TONE_A:08X} 0x{sz["tn"]:X}"')
    L.append("mpause 20")
    L.append(f'sendln "SYS_reg apply 0x{STUB:08X}"')
    L.append("mpause 20")
    L.append('sendln "apply"')
    return "\r\n".join(L) + "\r\n"


README = """K-S2 FILM-LOOK TEST CARD (launcher-free PoC)  --  RAM only, reversible
======================================================================

WHAT THIS IS
  A minimal test that applies ONE film look to a Custom Image preset WITHOUT
  the full KPx launcher, using the apply_klk1 stub (KPHB/APPLY.BIN). It writes
  the look matrix + sector coeffs + tone curve straight into RAM, per boot.

BEFORE YOU START  (do NOT skip)
  1. Camera firmware MUST be 1.20. Check first; all addresses are 1.20-only.
  2. Battery full. A hang is recovered by pulling the battery -- nothing here
     is flashed; everything but the unlock is RAM only.
  3. UNLOCK the camera first with the separate unlock card (00077860.551 +
     DEVELOP.MOD). That is the only persistent (NAND) step; undo card reverts it.

GO / NO-GO PROBE  (needs the board debug UART + a serial terminal)
  The apply path assumes the debug shell has SYS_rcftb (load file to RAM) and
  SYS_reg (register a command). These are KP names; they are NOT visible as
  strings in the K-S2 image, so confirm on the camera:
    CPU_DPRead 0x4094F574      -> should read the look-matrix area (sanity)
    SYS_rcftb ...  /  SYS_reg  -> do they respond?
  If yes: this card works. If no: the launcher port is required instead, and
  the command names/mechanism must be re-derived.
  (No serial access? You can only deploy blind and watch whether the look
  changes; the stub's DDR brick-guard + RAM-only make a blind try recoverable.)

USE
  1. Copy KPHB\\ and script\\ to the SD card root (keep the paths).
  2. Insert, boot. The camera runs script\\startup.ttl, which loads the stub +
     look files and runs "apply".
  3. Select Custom Image = {ci}  and shoot a JPEG. You should see the film look.
  4. Power-cycle to revert. Re-stage with --preset N for another film.

SAFETY
  * RAM only; power-cycle / battery-pull fully recovers (except the NAND unlock).
  * The stub never writes outside DDR 0x40000000-0xC0000000 (brick-guard).
  * clean_fn is 0 (DSB only). If the look looks stale/partial, the K-S2 L2-clean
    function (KP kphb_l2 0x403124A0 equiv) must be identified and baked in with
    stage_card.py --clean-fn 0x....

PRESETS AVAILABLE ON THIS CARD
{films}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset", type=int, default=3)
    ap.add_argument("--looks", default=str(LOOKS))
    ap.add_argument("--out", default=str(HERE.parents[1] / "ks2-looks" / "CARD-SETUP"))
    ap.add_argument("--clean-fn", type=lambda x: int(x, 0), default=0)
    a = ap.parse_args()

    looks = Path(a.looks)
    pid = a.preset
    lk = looks / "FILMS" / f"P{pid:02d}.LK"
    tn = looks / "FILMS" / f"P{pid:02d}.TN"
    for f in (looks / "LOOK.BIN", lk, tn):
        if not f.is_file():
            sys.exit(f"missing {f} -- run ks2films.py first (preset {pid})")

    out = Path(a.out)
    if out.exists():
        shutil.rmtree(out)
    (out / "KPHB" / "FILMS").mkdir(parents=True)
    (out / "script").mkdir()

    # 1) build APPLY.BIN (reuse build_apply)
    code = build_apply.assemble()
    nsp = SimpleNamespace(look=LOOK_A, sect=SECT_A, tone=TONE_A,
                          tone_dst=TONE_DST, tone_len=TONE_LEN, clean_fn=a.clean_fn)
    blob, _ = build_apply.bake(code, nsp)
    (out / "KPHB" / "APPLY.BIN").write_bytes(blob)

    # 2) copy the look files (all presets, so the card can test any of them)
    shutil.copy(looks / "LOOK.BIN", out / "KPHB" / "LOOK.BIN")
    for f in sorted((looks / "FILMS").glob("*")):
        shutil.copy(f, out / "KPHB" / "FILMS" / f.name)

    # 3) startup.ttl with REAL sizes
    sz = {"apply": len(blob), "look": (looks / "LOOK.BIN").stat().st_size,
          "lk": lk.stat().st_size, "tn": tn.stat().st_size}
    (out / "script" / "startup.ttl").write_text(startup_ttl(pid, sz), encoding="ascii")

    # 4) README
    films = "\n".join(f"  P{p:02d}  {name}" for p, name in sorted(FILM.items()))
    (out / "README.txt").write_text(
        README.format(ci=CI_NAME.get(pid, "?"), films=films), encoding="ascii")

    print(f"staged card at {out}")
    print(f"  APPLY.BIN {sz['apply']} (0x{sz['apply']:X}), LOOK.BIN 0x{sz['look']:X}, "
          f"P{pid:02d}.LK 0x{sz['lk']:X}, P{pid:02d}.TN 0x{sz['tn']:X}, clean_fn 0x{a.clean_fn:X}")
    print("  tree: KPHB/{APPLY.BIN,LOOK.BIN,FILMS/*}, script/startup.ttl, README.txt")


if __name__ == "__main__":
    main()
