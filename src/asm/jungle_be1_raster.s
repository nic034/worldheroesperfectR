| Jungle-only HUD threshold and SCB2 fill restoration.
| Preserve the fixed P1 helper and native IRQ entry; reset on every arena install.
        .text
        .global jungle_install_midpoint
jungle_install_midpoint:
        jsr     0x2f9d66
        cmpi.b  #0x18,0x3005(%a6)
        bne.s   .Ldone
        move.w  %sr,-(%sp)
        ori.w   #0x0700,%sr
        move.w  #0x0301,0x0532(%a6)
        move.l  #0x2f1a0,0x6a8e(%a6)
        move.w  #0x4ef9,0x6a8c(%a6)
        move.l  #jungle_scb2,0x6b0c(%a6)
        move.l  #0x2f2b0,0x6abc(%a6)
        move.w  #0x4ef9,0x6aba(%a6)
        | cmpi.l #$EAC6,D0 at $10EB18: replace low immediate word only.
        move.w  #0xe9cc,0x6b1c(%a6)
        move.w  (%sp)+,%sr
.Ldone:
        jmp     0x2fa864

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
        bcs.s   .Lbe_fill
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


| BE1C/BE1E: the SCB2 fill writes one column per iteration. D5,
| not D6, is the remaining DBF counter. On BE1E the data write
| completed, so the address already advanced once before interruption.
| All other PCs in this interval retain the original native classifier.
.Lbe_fill:
        cmpi.w  #0xbe20-0xbc12,%d0
        bcc.s   .Lbe_stock
        subi.w  #0xbe1c-0xbc12,%d0
        lsr.w   #1,%d0
        add.w   %d4,%d0
        sub.w   %d5,%d0
        bra.s   .Lfill_address
.Lbe_stock:
        | D0 already equals (PC-$BC12), upper word zero; convert to
        | the original (PC-$BBA2) offset without reloading PC. The
        | extra check plus conversion is cheaper than the old reload.
        addi.w  #0xbc12-0xbba2,%d0
        jmp     0x2f9e48
