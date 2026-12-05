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
| Explicit spacing: four idle NOPs before readdressing after a data
| write (one in title_data plus three in title_addr). Reads get four
| NOPs after selecting their address. Stream writes have >=16 cycles.
        .macro title_addr value
        nop
        nop
        nop
        move.w  \value,(%a1)
        .endm
        .macro title_data value
        move.w  \value,2(%a1)
        nop
        .endm
        .macro title_read_wait
        nop
        nop
        nop
        nop
        .endm
title_logo:
        movem.l %d0-%d7/%a0-%a2,-(%sp)
        lea     0x3c0000,%a1
        move.w  4(%a1),-(%sp)          | preserve caller's VRAM modulo
        move.w  #1,4(%a1)
| Stock title may rewrite these FIX words; keep their removal idempotent.
        title_addr #0x73b0
        title_data #0x0520
        title_addr #0x73d0
        title_data #0x0520
        title_addr #0x8200+TITLE_FIRST_SPRITE
        title_read_wait
        cmpi.w  #TITLE_GEOMETRY,(%a1)
        bne     .Linitialize
        title_addr #TITLE_AGE_SLOT
        title_read_wait
        move.w  (%a1),%d6
        move.w  %d6,%d5
        andi.w  #0xff00,%d5
        cmpi.w  #TITLE_AGE_TAG,%d5
        bne     .Linitialize
        andi.w  #0xff,%d6
        addq.b  #1,%d6
        bne.s   .Lage_update
        move.w  #TITLE_CYCLE,%d6
.Lage_update:
        movea.w %d6,%a0
        andi.l  #TITLE_CYCLE-1,%d6
        beq     .Lstore               | both wraps are already all-normal
        divu.w  #3,%d6
        swap    %d6
        tst.w   %d6
        bne     .Lstore               | phase unchanged: no tile writes
        swap    %d6
        lsl.w   #1,%d6
        subi.w  #14,%d6
| Each pair of adjacent rows shares an offset. Only offsets 0,2,8,12
| change on a phase advance. All such pairs now contain visible art.
        move.w  #0x8000,%d2
        move.w  #TITLE_FIRST_SPRITE,%d3
        moveq   #19,%d7
.Ldelta_col:
        move.w  %d3,%d0
        lsl.w   #6,%d0
        move.w  %d6,%d5
        addi.w  #12,%d5
        moveq   #6,%d1
.Ldelta_pair:
        cmpi.w  #12,%d5
        bhi.s   .Ldelta_next
        move.w  #0xf910,%d4
        tst.w   %d5
        beq.s   .Ldelta_write
        cmpi.w  #2,%d5
        beq.s   .Ldelta_bright
        cmpi.w  #8,%d5
        beq.s   .Ldelta_write
        cmpi.w  #12,%d5
        bne.s   .Ldelta_next
        move.w  #0xfa10,%d4
        bra.s   .Ldelta_write
.Ldelta_bright:
        move.w  #0xf810,%d4
.Ldelta_write:
        title_addr %d0
        title_data %d2
        title_data %d4
        addq.w  #1,%d2
        title_data %d2
        title_data %d4
        subq.w  #1,%d2
.Ldelta_next:
        addq.w  #4,%d0
        addq.w  #2,%d2
        subq.w  #2,%d5
        dbra    %d1,.Ldelta_pair
        subq.w  #2,%d6
        addq.w  #1,%d3
        dbra    %d7,.Ldelta_col
        bra     .Lstore
.Linitialize:
| Age zero has no visible art or glow. Initialize once instead of
| rewriting palettes, geometry and every tile on every frame.
        lea     logo_shine_palette(%pc),%a0
        lea     0x401f00,%a2
        moveq   #47,%d0
.Lpalette:
        move.w  (%a0)+,(%a2)+
        dbra    %d0,.Lpalette
        move.w  #TITLE_FIRST_SPRITE,%d3
        moveq   #0,%d4
        moveq   #19,%d7
.Linit_col:
        move.w  %d3,%d0
        lsl.w   #6,%d0
        title_addr %d0
        moveq   #13,%d1
.Linit_tile:
        title_data #TITLE_BLANK_TILE
        title_data #0xfa10
        dbra    %d1,.Linit_tile
        move.w  %d3,%d0
        ori.w   #0x8000,%d0
        title_addr %d0
        title_data #0x0fff
        move.w  %d3,%d0
        ori.w   #0x8400,%d0
        title_addr %d0
        title_data %d4
        move.w  %d3,%d0
        ori.w   #0x8200,%d0
        title_addr %d0
        title_data #TITLE_GEOMETRY
        addq.w  #1,%d3
        addi.w  #0x800,%d4
        dbra    %d7,.Linit_col
        suba.l  %a0,%a0
.Lstore:
        move.w  %a0,%d6
        ori.w   #TITLE_AGE_TAG,%d6
        title_addr #TITLE_AGE_SLOT
        title_data %d6
        nop
        nop
        nop
        move.w  (%sp)+,4(%a1)
        movem.l (%sp)+,%d0-%d7/%a0-%a2
        rts
        .even
title_clear:
        movem.l %d0-%d1/%a1,-(%sp)
        lea     0x3c0000,%a1
        move.w  #0x8200+TITLE_FIRST_SPRITE,%d0
        moveq   #19,%d1
1:      title_addr %d0
        title_data #0
        addq.w  #1,%d0
        dbra    %d1,1b
        title_addr #TITLE_AGE_SLOT
        title_data #0
        movem.l (%sp)+,%d0-%d1/%a1
        rts
| Match the colour indices in the approved title palette. Keep black
| fixed so the reflection only changes the artwork.
logo_shine_palette:
        .word   0x0000,0x0000,0x3004,0x425b,0x58bf,0x1aef,0x5bff,0x3eff
        .word   0x7711,0x1e52,0x4fb6,0x5fd8,0x7fea,0x6ffd,0x5fed,0x7fff
        .word   0x0000,0x0000,0x0004,0x7029,0x346f,0x15bf,0x37df,0x1bff
        .word   0x6601,0x6c11,0x4f62,0x4f94,0x4fc7,0x5ff9,0x7fba,0x7fff
logo_palette:
        .incbin "title_palette.bin"
