| « R » sous le TM de l'écran titre : 2 sprites (378-379), tuiles 0x18000-0x18005 (C-ROM 0xC00000), palette 0x4F
        .section .c5,"ax"            | 0x4d7b8 (bloc debug mort, 58 octets)
title_r:
        jsr     0xe7aa               | attente d'image d'origine de la boucle titre
        movem.l %d0-%d1/%a0-%a1,-(%sp)
        lea     R_DATA,%a0
        lea     0x3c0000,%a1
1:      move.w  (%a0)+,%d0          | adresse posée à chaque mot : le modulo VRAM de WHP n'est pas touché
        cmpi.w  #-1,%d0
        beq.s   3f
        move.w  (%a0)+,%d1
2:      move.w  %d0,(%a1)
        move.w  (%a0)+,2(%a1)
        addq.w  #1,%d0
        dbra    %d1,2b
        bra.s   1b
3:      movem.l (%sp)+,%d0-%d1/%a0-%a1
        rts
        .section .c6,"a"             | 0x4d802 (bloc debug mort, 60 octets)
R_DATA:
        .word 378*64, 5, 0x8000, 0x4f10, 0x8001, 0x4f10, 0x8002, 0x4f10     | SCB1 colonne 0
        .word 379*64, 5, 0x8003, 0x4f10, 0x8004, 0x4f10, 0x8005, 0x4f10     | SCB1 colonne 1
        .word 0x8000+378, 1, 0x0fff, 0x0fff                                 | SCB2 taille pleine
        .word 0x8200+378, 1, ((496-129)<<7)+3, 0x0040                       | SCB3 y=129, 3 tuiles, colonne 2 collée
        .word 0x8400+378, 1, 230<<7, 0                                      | SCB4 x=230
        .word 0xffff
