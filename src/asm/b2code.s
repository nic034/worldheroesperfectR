| Code de la banque DM : panorama WH2 (0x20950C-0x2099E1, recopié tel quel, tests de $300F neutralisés)
        .equ    O,0x20950c
        .section .b2,"ax"
pano:   .incbin "pano.bin"
        .equ    P_SETUP,pano+(0x209766-O)
        .equ    P_DRAW, pano+(0x20992a-O)
        .global B2_V1,B2_V2,B2_H1,B2_H2,B2_POS,B2_INIT
        .equ    B2_V1, pano+(0x209546-O)
        .equ    B2_V2, pano+(0x209512-O)
        .equ    B2_H1, pano+(0x209580-O)
        .equ    B2_H2, pano+(0x20963c-O)
        .equ    B2_POS,pano+(0x2097b8-O)
        .even
B2_INIT:
        move.w  #0x8432,0x108504
        lea     pstruct(%pc),%a0
        jsr     P_SETUP
        moveq   #0,%d0
        moveq   #0,%d1
        moveq   #0x10,%d2
        jsr     P_DRAW
        rts
pstruct: .long  0,0,0,0,pairs
        .word   0x0032,0
pairs:  .long   PANO_B,PANO_A
