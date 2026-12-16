| Fixed P1 helper for the compact IPS kit. The hook at $2F8E10 lives in
| selector 4 historically called this installer. The current selector-4
| installer is in jungle_hud_raster.s; fixed P1 bytes and the shared
| paired-floor/classifier entry points are preserved for other arenas.
        .text
        .global jungle_midpoint, jungle_install_midpoint, floor_enable_pairs, jungle_floor_write
| IRQ2 phase stays anchored by the original VBlank timer. The handler
| consumes two positions per interrupt, including on skipped writes.
jungle_midpoint:
        move.l  %usp,%a0
        addq.l  #2,%a0
        move.l  %a0,%usp
        move.w  8(%sp),%d0
        andi.w  #0x0700,%d0
        jmp     0x10ea94
jungle_install_midpoint:
        jsr     0x2f9d66
        cmpi.b  #0x18,0x3005(%a6)
        bne.s   .Ldone
floor_enable_pairs:
        move.w  %sr,-(%sp)
        ori.w   #0x0700,%sr
        move.w  #0x0301,0x0532(%a6)    | 2 * ($180 + 1) - 1 pixel clocks
        move.l  #jungle_midpoint,0x6a8e(%a6)
        move.w  #0x4ef9,0x6a8c(%a6)
        move.l  #jungle_scb2,0x6b0c(%a6)
        move.l  #jungle_fast_floor,0x6abc(%a6)
        move.w  #0x4ef9,0x6aba(%a6)
        move.w  (%sp)+,%sr
.Ldone:
        jmp     0x2fa864

| Additional verified interruptions in WHP's sprite upload. The setup and
| return sites write a new address before their next data access. The SCB2
| fills preserve the address in the interrupted D0 and advance by one per
| column. Reuse the native checked writer for the final VRAM restore.
jungle_scb2:
        move.l  10(%sp),%d0
        subi.l  #0xbc12,%d0
        | One unsigned range check covers PCs below and above this window.
        | The remaining offsets fit in a word. Return to the bank's handler
        | immediately for its sprite clears and other VRAM writers.
        cmpi.l  #0xc0ac-0xbc12,%d0
        bcc.s   .Lstock
        cmpi.w  #0xbc6e-0xbc12,%d0
        bcs.s   .Lsafe
        cmpi.w  #0xbc70-0xbc12,%d0
        bcs.s   .Lstock
        cmpi.w  #0xbc92-0xbc12,%d0
        bcs.s   .Lfill_prepare
        beq.s   .Lfill_write
        cmpi.w  #0xbc94-0xbc12,%d0
        beq.s   .Lfill_advance
        cmpi.w  #0xbce4-0xbc12,%d0
        beq.s   .Lsafe
        cmpi.w  #0xbdfa-0xbc12,%d0
        bcs.s   .Lstock
        cmpi.w  #0xbe1c-0xbc12,%d0
        bcs.s   .Lfill_prepare
        cmpi.w  #0xbe30-0xbc12,%d0
        bcs.s   .Lstock
        cmpi.w  #0xbe38-0xbc12,%d0
        bcs.s   .Lsafe
        cmpi.w  #0xbf54-0xbc12,%d0
        bcs.s   .Lstock
        cmpi.w  #0xbf96-0xbc12,%d0
        bcs.s   .Lsafe
        cmpi.w  #0xc06e-0xbc12,%d0
        bcs.s   .Lstock
        cmpi.w  #0xc08c-0xbc12,%d0
        bcs.s   .Lsafe
        cmpi.w  #0xc08e-0xbc12,%d0
        bcc.s   .Lsafe
.Lstock:
        jmp     0x2f9e3e
.Lsafe:
        moveq   #-2,%d0
        jmp     0x2f9fb0
.Lfill_advance:
        moveq   #1,%d0
        bra.s   .Lfill_offset
.Lfill_write:
        moveq   #0,%d0
.Lfill_offset:
        add.w   %d4,%d0
        sub.w   %d6,%d0
        bra.s   .Lfill_address
.Lfill_prepare:
        moveq   #0,%d0
.Lfill_address:
        add.w   2(%sp),%d0
        jmp     0x2f9fb0

        | Safe IRQ path. A0 points to the second of the paired positions.
        | Round their midpoint while preserving the original tile owner and
        | advance the cursor by the word that remains after the IRQ prologue.
        .org    jungle_midpoint+0x110  | keep the floor write at $2F2C0
jungle_fast_floor:
        move.w  (%a0),%d0
        sub.w   -2(%a0),%d0
        asr.w   #1,%d0
        add.w   -2(%a0),%d0
        addi.w  #64,%d0
jungle_floor_write:
        move.w  %d0,0x3c0002
        addq.l  #2,%a0
        jmp     0x10eac0
