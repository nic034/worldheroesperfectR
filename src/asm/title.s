| R du titre : un sprite 378, 3 tuiles verticales; deux motifs (normal/reflet).
| Compteur 16 bits WHP $206 : 296 images = 5,001 s à 59,185 Hz.
| Les 12 premières images de chaque période affichent le reflet (203 ms).
| Pas d'écriture de palette ou de modification du modulo VRAM.
        .section .c5,"ax"            | 0x4d7b8 (58 octets)
title_r:
        jsr     0xe7aa
        movem.l %d0-%d2/%a0-%a1,-(%sp)
        lea     0x3c0000,%a1
        moveq   #0,%d2
        move.w  0x206(%a6),%d2
        subi.w  #104,%d2              | déphase le reflet après apparition du logo
        divu.w  #296,%d2
        swap    %d2
        cmpi.w  #12,%d2
        scs     %d2
        andi.w  #3,%d2               | reflet : tuiles 0x18003-5
        ori.w   #0x8000,%d2
        move.w  #378*64,%d0
        moveq   #2,%d1
        jmp     title_draw
        .section .c6,"ax"            | 0x4d802 (60 octets)
title_draw:
1:      move.w  %d0,(%a1)
        move.w  %d2,2(%a1)
        addq.w  #1,%d0
        move.w  %d0,(%a1)
        move.w  #0x4f10,2(%a1)
        addq.w  #1,%d0
        addq.w  #1,%d2
        dbra    %d1,1b
        lea     R_GEOM(%pc),%a0
        moveq   #2,%d1
2:      move.w  (%a0)+,(%a1)
        move.w  (%a0)+,2(%a1)
        dbra    %d1,2b
        movem.l (%sp)+,%d0-%d2/%a0-%a1
        rts
R_GEOM:
        .word   0x8000+378,0x0fff
        .word   0x8200+378,((496-132)<<7)+3
        .word   0x8400+378,234<<7
