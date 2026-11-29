| Full title logo. Fixed-ROM trampoline masks interrupts only while bank 1
| is selected; the original title loop runs in bank 0. No changes to gameplay.
        .section .c5,"ax"
title_r:
        jsr     0xe7aa
        move.w  %sr,-(%sp)
        ori.w   #0x0700,%sr
        move.w  #1,0x2ffff0
        jsr     title_logo
        move.w  #0,0x2ffff0
        move.w  (%sp)+,%sr
        rts
        .section .c6,"ax"
| Original exits from title: test player start before attract-mode conditions.
| The caller's return address is preserved by the fixed-ROM JMP hook.
title_exit:
        tst.b   0x3408(%a6)
        bne.s   1f
        cmpi.b  #3,0x7dae(%a6)
        beq.s   2f
        cmpi.b  #0xff,0x3074(%a6)
        bne.s   2f
1:      move.w  %sr,-(%sp)
        ori.w   #0x0700,%sr
        move.w  #1,0x2ffff0
        jsr     title_clear
        move.w  #0,0x2ffff0
        move.w  (%sp)+,%sr
        rts
2:      jmp     0x1ae24
        .section .logo,"ax"
title_logo:
        movem.l %d0-%d7/%a0-%a2,-(%sp)
        lea     0x3c0000,%a1
        lea     logo_palette(%pc),%a0
        lea     0x401f40,%a2            | palette FA, unused by stock title sprites
        moveq   #15,%d0
0:      move.w  (%a0)+,(%a2)+
        dbra    %d0,0b
| Remove only stock TM from FIX; approved artwork already includes its TM.
        move.w  #0x73b0,(%a1)
        move.w  #0x0520,2(%a1)
        move.w  #0x73d0,(%a1)
        move.w  #0x0520,2(%a1)
        moveq   #0,%d2
        move.w  0x206(%a6),%d2
        subi.w  #104,%d2
        divu.w  #296,%d2
        swap    %d2
        cmpi.w  #12,%d2
        bcs.s   2f
        move.w  #0x8000,%d2
        bra.s   3f
2:      move.w  #0x8118,%d2
3:      move.w  #355,%d3
        move.w  #0,%d4
        moveq   #19,%d7
4:      move.w  %d3,%d0
        ori.w   #0x8000,%d0
        move.w  %d0,(%a1)
        move.w  #0x0fff,2(%a1)
        move.w  %d3,%d0
        ori.w   #0x8200,%d0
        move.w  %d0,(%a1)
        move.w  #0xf80e,2(%a1)         | y=0, fourteen tiles, independent column
        move.w  %d3,%d0
        ori.w   #0x8400,%d0
        move.w  %d0,(%a1)
        move.w  %d4,2(%a1)
        move.w  %d3,%d0
        lsl.w   #6,%d0
        moveq   #13,%d1
5:      move.w  %d0,(%a1)
        move.w  %d2,2(%a1)
        addq.w  #1,%d0
        move.w  %d0,(%a1)
        move.w  #0xfa10,2(%a1)
        addq.w  #1,%d0
        addq.w  #1,%d2
        dbra    %d1,5b
        addq.w  #1,%d3
        addi.w  #0x800,%d4
        dbra    %d7,4b
        movem.l (%sp)+,%d0-%d7/%a0-%a2
        rts
        .even
title_clear:
        movem.l %d0-%d1/%a1,-(%sp)
        lea     0x3c0000,%a1
        move.w  #0x8200+355,%d0
        moveq   #19,%d1
1:      move.w  %d0,(%a1)
        move.w  #0,2(%a1)
        addq.w  #1,%d0
        dbra    %d1,1b
        movem.l (%sp)+,%d0-%d1/%a1
        rts
logo_palette:
        .incbin "title_palette.bin"
