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
        .equ    TITLE_FIRST_SPRITE,355
        .equ    TITLE_GEOMETRY,0xf80e
        .equ    TITLE_AGE_SLOT,TITLE_FIRST_SPRITE*64+62
        .equ    TITLE_AGE_TAG,0x5700
        .equ    TITLE_CYCLE,128
        .equ    TITLE_BLANK_TILE,0x8000 | col 0, row 0 is opaque black
title_logo:
        movem.l %d0-%d7/%a0-%a2,-(%sp)
        lea     0x3c0000,%a1
        lea     logo_shine_palette(%pc),%a0
        lea     0x401f00,%a2            | F8 bright, F9 glow, FA original
        moveq   #47,%d0
0:      move.w  (%a0)+,(%a2)+
        dbra    %d0,0b
| Remove only stock TM from FIX; approved artwork already includes its TM.
        move.w  #0x73b0,(%a1)
        move.w  #0x0520,2(%a1)
        move.w  #0x73d0,(%a1)
        move.w  #0x0520,2(%a1)
| Use the last, undisplayed tile word of the first title sprite as a timer.
| The stock title setup and title_clear hide the sprite before it is reused.
        move.w  #0x8200+TITLE_FIRST_SPRITE,(%a1)
        cmpi.w  #TITLE_GEOMETRY,(%a1)
        bne.s   .Lage_start
        move.w  #TITLE_AGE_SLOT,(%a1)
        move.w  (%a1),%d6
        move.w  %d6,%d5
        andi.w  #0xff00,%d5
        cmpi.w  #TITLE_AGE_TAG,%d5
        bne.s   .Lage_start
        andi.w  #0xff,%d6
        addq.b  #1,%d6
        bne.s   .Lage_store
        move.w  #TITLE_CYCLE,%d6       | repeat the sweep without hiding the logo
        bra.s   .Lage_store
.Lage_start:
        moveq   #0,%d6
.Lage_store:
        move.w  #TITLE_AGE_SLOT,(%a1)
        move.w  %d6,%d5
        ori.w   #TITLE_AGE_TAG,%d5
        move.w  %d5,2(%a1)
        movea.w %d6,%a0               | first cycle reveals the artwork
| Move the light one column every three frames, diagonally across the tiles.
        andi.l  #TITLE_CYCLE-1,%d6
        divu.w  #3,%d6
        lsl.w   #1,%d6                 | byte offset into the attribute table
        subi.w  #14,%d6                | let the band enter from the left
        lea     shine_attributes(%pc),%a2
        move.w  #0x8000,%d2
        move.w  #TITLE_FIRST_SPRITE,%d3
        move.w  #0,%d4
        moveq   #19,%d7
4:      move.w  %d3,%d0
        ori.w   #0x8000,%d0
        move.w  %d0,(%a1)
        move.w  #0x0fff,2(%a1)
        move.w  %d3,%d0
        ori.w   #0x8200,%d0
        move.w  %d0,(%a1)
        move.w  #TITLE_GEOMETRY,2(%a1)  | y=0, fourteen tiles, independent column
        move.w  %d3,%d0
        ori.w   #0x8400,%d0
        move.w  %d0,(%a1)
        move.w  %d4,2(%a1)
        move.w  %d3,%d0
        lsl.w   #6,%d0
        moveq   #13,%d1
5:      move.w  %d1,%d5
        andi.w  #14,%d5
        add.w   %d6,%d5
        move.w  %d0,(%a1)
        tst.w   %d5
        bpl.s   .Ldraw_art
        cmpa.w  #TITLE_CYCLE,%a0
        bcc.s   .Ldraw_art
        move.w  #TITLE_BLANK_TILE,2(%a1)
        bra.s   .Ldraw_attr
.Ldraw_art:
        move.w  %d2,2(%a1)
.Ldraw_attr:
        addq.w  #1,%d0
        move.w  %d0,(%a1)
        cmpi.w  #10,%d5
        bhi.s   6f
        move.w  (%a2,%d5.w),2(%a1)
        bra.s   7f
6:      move.w  #0xfa10,2(%a1)
7:      addq.w  #1,%d0
        addq.w  #1,%d2
        dbra    %d1,5b
        subq.w  #2,%d6
        addq.w  #1,%d3
        addi.w  #0x800,%d4
        dbra    %d7,4b
        movem.l (%sp)+,%d0-%d7/%a0-%a2
        rts
        .even
title_clear:
        movem.l %d0-%d1/%a1,-(%sp)
        lea     0x3c0000,%a1
        move.w  #0x8200+TITLE_FIRST_SPRITE,%d0
        moveq   #19,%d1
1:      move.w  %d0,(%a1)
        move.w  #0,2(%a1)
        addq.w  #1,%d0
        dbra    %d1,1b
        move.w  #TITLE_AGE_SLOT,(%a1)
        move.w  #0,2(%a1)
        movem.l (%sp)+,%d0-%d1/%a1
        rts
shine_attributes:
        .word   0xf910,0xf810,0xf810,0xf810,0xf910,0xf910
| Match the colour indices in the approved title palette. Keep black
| fixed so the reflection only changes the artwork.
logo_shine_palette:
        .word   0x0000,0x0000,0x3004,0x425b,0x58bf,0x1aef,0x5bff,0x3eff
        .word   0x7711,0x1e52,0x4fb6,0x5fd8,0x7fea,0x6ffd,0x5fed,0x7fff
        .word   0x0000,0x0000,0x0004,0x7029,0x346f,0x15bf,0x37df,0x1bff
        .word   0x6601,0x6c11,0x4f62,0x4f94,0x4fc7,0x5ff9,0x7fba,0x7fff
logo_palette:
        .incbin "title_palette.bin"
