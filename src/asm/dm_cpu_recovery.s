| Fixed P1 helper in the unused tail of the existing Turbo motion reservation.
| Entry replaces BTST / BNE / BRA in the DM getup dispatcher. The caller
| already rejects the third fall and countdown beyond 9. Preserve native
| human input path, and the original project CPU probability/count gates.
        .text
        .global dm_cpu_recovery
dm_cpu_recovery:
        btst    %d1,0x3408(%a6)
        beq.s   .Lcpu
        jmp     0x2f9bc4
.Lcpu:
        cmpi.b  #5,-0x20f6(%a6)
        bcs.s   .Lskip
        move.b  0x207(%a6),%d0
        andi.w  #0x3f,%d0
        bne.s   .Lskip
        moveq   #0,%d0
        move.b  0x6216(%a6),%d0
        bne.s   .Llevel
        moveq   #1,%d0
.Llevel:
        lea     0xc04200,%a2
        moveq   #0,%d1
        move.b  0x30d7(%a6),%d1
        move.b  (%a2,%d1.w),%d1
        move.b  (%a2,%d1.w),%d1
        andi.w  #0xf,%d1
        cmp.b   %d1,%d0
        bcs.s   .Lskip
        jmp     0x2f9bf4
.Lskip:
        jmp     0x2f98dc
