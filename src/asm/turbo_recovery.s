        .equ SPEED,0x105f80
        .equ MARKER,0xa5
        .text
        .global turbo_recovery,turbo_recovery_store,turbo_recovery_scaled

| Opt-in preview. The three entries below identify a single long recovery
| pose each. Match the script position, original duration and phase flags.
| Do not adjust the interpreter clock, hitstop or any other pose.
turbo_recovery:
        cmpi.b  #MARKER,SPEED
        bne.s   .Lstore
        cmpi.b  #2,0x10b004
        bne.s   .Lstore
        tst.b   0x10c120
        bne.s   .Lstore
        cmpa.l  #0x100000,%a5
        beq.s   .Lplayer
        cmpa.l  #0x100100,%a5
        bne.s   .Lstore
.Lplayer:
        move.l  %a1,-(%sp)
        lea     .Lposes(%pc),%a1
.Lnext:
        tst.l   (%a1)
        beq.s   .Ldone
        cmpa.l  (%a1)+,%a0
        bne.s   .Lskip
        cmp.w   (%a1),%d0
        bne.s   .Ldone
        move.l  %a2,-(%sp)
        movea.l 2(%a1),%a2
        cmpa.l  0x60d4(%a5),%a2
        movea.l (%sp)+,%a2
        bne.s   .Ldone
        movea.l (%sp)+,%a1
        move.l  %d1,-(%sp)
        move.w  %d0,%d1
        subq.w  #2,%d1
        clr.w   0x60e0(%a5)
turbo_recovery_scaled:
        move.b  %d1,0x60e0(%a5)
        movem.l (%sp)+,%d1
        rts
.Lskip:
        addq.l  #6,%a1
        bra.s   .Lnext
.Ldone:
        movea.l (%sp)+,%a1
.Lstore:
        clr.w   0x60e0(%a5)
turbo_recovery_store:
        move.b  %d0,0x60e0(%a5)
        rts

.Lposes:
        .long   0x07b022             | Hanzou Dragon Wave
        .word   22
        .long   0x10000001
        .long   0x0b16c0             | Kidd Shark Knuckle
        .word   15
        .long   0x14000001
        .long   0x0b1874             | Kidd Shark Upper
        .word   25
        .long   0x14000001
        .long   0
