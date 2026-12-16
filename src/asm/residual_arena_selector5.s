| Selector5 only. Incoming D0.w = interrupted PC - $99DE. The negative
| branch excludes P1 compressed range C52C..C57A, so old JMP/P1 classifier
| fallback is 80 cycles before reaching $2F86E0. Keep unmatched 80 cycles.
| Trampoline BRA.w from $2F9FFA to this pad costs 10 cycles.
        .section .pad,"ax"
selector5_v3:
        cmpi.w  #0xbe66-0x99de,%d0
        .word   0x67e0              | beq.s $2f8764: existing fresh-address case
        .word   0x6200,0x2846       | bhi.w $2fafcc: upper half, 10c taken/12c not
        cmpi.w  #0xbcd4-0x99de,%d0
        beq.s   .Lscb3
        nop
        nop
        nop
        nop
        .word   0x6000,0xff48       | bra.w $2f86e0: 10+44+16+10=80 cycles
.Lscb3:
        .word   0x6000,0x2848       | bra.w $2fafe4
        .section .extra,"ax"
selector5_v3_upper:
        cmpi.w  #0xc1b2-0x99de,%d0   | stream setup dispatch, no VRAM data yet
        beq.s   .Lfresh
        cmpi.w  #0xc2a6-0x99de,%d0   | setup always reaches C3F0 fresh address
        beq.s   .Lfresh
        jmp     0x2f86e0             | 10+58+12=80 cycles
.Lfresh:
        jmp     0x2f9ff6
selector5_v3_scb3:
        moveq   #0,%d0
        move.w  2(%sp),%d0
        lsr.w   #1,%d0
        addi.w  #0x8201,%d0
        jmp     0x2f9fb0
