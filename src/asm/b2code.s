| Code d'une banque DM : panorama WH2 (0x20950C-0x2099E1, recopié tel quel, tests de $300F neutralisés)
| Même disposition dans toutes les banques DM (les aiguillages de la ROM fixe visent des adresses fixes).
        .equ    O,0x20950c
        .section .b2,"ax"
pano:   .incbin "pano.bin"
        .equ    P_SETUP,pano+(0x209766-O)
        .equ    P_DRAW, pano+(0x20992a-O)
        .global B2_V1,B2_V2,B2_H1,B2_H2,B2_POS,B2_INIT,B2_OBJ,B2_TITLE,B2_STAGE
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
        move.b  0x10b005,%d0
        subi.w  #ID0,%d0                | 0 ou 1 : premier ou second stage de la banque
        moveq   #0,%d1
        moveq   #0x10,%d2
        jsr     P_DRAW
        rts
| objets du stage DM (arbitre, pièges…) : à porter ; les objets de stage WHP ne sont pas créés
B2_OBJ: rts
| titre de stage WHP en début de round : pas de titre WHP en DM (WH2 a son propre avant-combat, à porter).
| Même minutage que WHP (0x1D33E) pour ne pas changer le démarrage du round ; objet placé hors de l'écran.
B2_TITLE:
        move.w  #0xdb00,8(%a5)
        move.l  #0xf000f000,(%a5)
        move.w  #0x46,0x70(%a5)
        move.l  #0x1d370,4(%a5)
        rts
| choix du stage DM (appelé par le crochet de stage, banque 2 posée provisoirement) :
| comme WH2 0xAD6A : stage = personnage adverse + 0x10 (table WH2 -> id WHP), 1 joueur = adversaire ordinateur ;
| 2 joueurs = personnage du joueur 2 (WH2 : joueur sans victoire consécutive ; compteur absent de WHP) ;
| personnage sans stage DM dans WH2 (Jack, Ryofu, Zeus, Neo-Dio, Gokuu) -> stage aléatoire (décision de Nicolas).
| retour d0.w = banque DM du stage
B2_STAGE:
        lea     0x106104,%a0            | joueur 2 (personnage + 1 en $6004)
        cmpi.b  #2,0x10b408             | seul le joueur 2 en jeu -> adversaire = joueur 1
        bne.s   1f
        lea     0x106004,%a0
1:      moveq   #0,%d0
        move.b  (%a0),%d0
        subq.b  #1,%d0
        cmpi.b  #14,%d0
        bcc.s   3f
        move.b  stagetab(%pc,%d0.w),%d0
2:      move.b  %d0,0x10b005
        subi.b  #0x15,%d0
        lsr.b   #1,%d0
        addq.b  #2,%d0
        ext.w   %d0
        rts
3:      jsr     0x1375a
        andi.w  #7,%d0
        addi.b  #0x15,%d0
        bra.s   2b
stagetab: .incbin "stagetab.bin"
        .even
pstruct: .long  0,0,0,0,pairs
        .word   0x0032,0
pairs:  .long   PB0,PA0,PB1,PA1
