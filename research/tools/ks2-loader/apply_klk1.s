@ ============================================================================
@ apply_klk1.s - minimal KLK1 look-apply stub for Pentax K-S2 (PRIME IV, ARMv7-A)
@
@ Applies ONE Custom Image film look without the full KPx launcher: writes a
@ look matrix (LOOK.BIN) and sector coefficients (Pnn.LK) via KLK1 addr/val
@ lists, then copies a tone table (Pnn.TN = raw u16[16385]) to TONE.
@
@ Position-independent A32. Finds its own job table via PC-relative ADR, so it
@ does NOT depend on the shell passing anything in r0. Load this blob to a known
@ RAM address, load the 3 data files to the addresses baked into `job` by
@ build_apply.py, then invoke the blob's entry (e.g. SYS_reg + call-by-name).
@
@ SAFETY (brick-guard): a KLK1 pair is written ONLY if its target address is in
@ DDR [0x40000000, 0xC0000000). A corrupt or wrong file can never poke a
@ register or code outside DDR. Tone copy is bounded by tone_len.
@
@ Build:  python3 build_apply.py  (keystone; bakes load addrs into `job`)
@ or:     arm-none-eabi-gcc -nostdlib -Ttext=0 -o a.elf apply_klk1.s
@         arm-none-eabi-objcopy -O binary a.elf APPLY.BIN   (then patch `job`)
@ ============================================================================
    .syntax unified
    .arm

_start:
    push    {lr}
    adr     r0, job             @ r0 = &job  (PC-relative; independent of load addr)
    bl      apply_look
    pop     {pc}                @ return to caller; r0 = total writes applied

@ ---- apply_look(r0 = job*) -> r0 = total KLK1 writes applied ----------------
@ job words: +0 look_klk1  +4 sect_klk1  +8 tone_src
@            +12 tone_dst  +16 tone_len  +20 clean_fn
apply_look:
    push    {r4-r6, lr}
    mov     r4, r0
    mov     r6, #0              @ r6 = running total

    ldr     r0, [r4, #0]        @ LOOK.BIN KLK1 (matrix writes)
    bl      apply_klk1
    add     r6, r6, r0
    ldr     r0, [r4, #4]        @ Pnn.LK KLK1 (SECT writes)
    bl      apply_klk1
    add     r6, r6, r0

    ldr     r2, [r4, #8]        @ tone_src (raw u16[16385]) or 0
    cmp     r2, #0
    beq     notone
    ldr     r1, [r4, #12]       @ tone_dst (TONE)
    ldr     r3, [r4, #16]       @ tone_len (bytes)
tcopy:
    cmp     r3, #0
    beq     notone
    ldrb    r0, [r2], #1
    strb    r0, [r1], #1
    sub     r3, r3, #1
    b       tcopy
notone:
    dsb     sy                  @ complete all writes before the consumer reads them
    ldr     r5, [r4, #20]       @ clean_fn (K-S2 kphb_l2 / L2-clean equivalent) or 0
    cmp     r5, #0
    blxne   r5
    dsb     sy
    isb     sy
    mov     r0, r6
    pop     {r4-r6, pc}

@ ---- apply_klk1(r0 = blob*) -> r0 = writes applied -------------------------
@ blob = 'KLK1', u32 count, count*(u32 addr, u32 val). null or bad magic -> 0.
apply_klk1:
    cmp     r0, #0
    moveq   r0, #0
    bxeq    lr
    push    {r4-r7, lr}
    mov     r4, r0
    ldr     r5, [r4]            @ magic word
    movw    r6, #0x4C4B         @ 'KLK1' as little-endian u32 = 0x314B4C4B
    movt    r6, #0x314B
    cmp     r5, r6
    bne     bad
    ldr     r5, [r4, #4]        @ count
    add     r4, r4, #8          @ -> first pair
    movw    r6, #0x0000         @ r6 = 0x40000000  (DDR low bound, inclusive)
    movt    r6, #0x4000
    movw    r7, #0x0000         @ r7 = 0xC0000000  (DDR high bound, exclusive)
    movt    r7, #0xC000
    mov     r3, #0              @ index
    mov     r0, #0              @ writes applied
kloop:
    cmp     r3, r5
    bge     kdone
    ldr     r1, [r4], #4        @ addr
    ldr     r2, [r4], #4        @ val
    add     r3, r3, #1
    cmp     r1, r6
    blo     kloop               @ addr < 0x40000000 -> skip (guard)
    cmp     r1, r7
    bhs     kloop               @ addr >= 0xC0000000 -> skip (guard)
    str     r2, [r1]
    add     r0, r0, #1
    b       kloop
kdone:
    pop     {r4-r7, pc}
bad:
    mov     r0, #0
    pop     {r4-r7, pc}

    .align  2
job:
    .word   0                   @ +0  look_klk1  (LOOK.BIN load address)
    .word   0                   @ +4  sect_klk1  (Pnn.LK  load address)
    .word   0                   @ +8  tone_src   (Pnn.TN  load address)
    .word   0x4096111c          @ +12 tone_dst   (K-S2 TONE)
    .word   32770               @ +16 tone_len   (16385 * 2)
    .word   0                   @ +20 clean_fn    (K-S2 kphb_l2 equiv; 0 = skip)
