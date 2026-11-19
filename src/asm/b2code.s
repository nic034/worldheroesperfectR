| Code d'une banque DM : panorama WH2 (0x20950C-0x2099E1, recopié tel quel, tests de $300F neutralisés)
| Même disposition dans toutes les banques DM (les aiguillages de la ROM fixe visent des adresses fixes).
        .equ    O,0x20950c
        .section .b2,"ax"
| table du répartiteur TRAP #15 (adresse fixe 0x2F8800 dans toutes les banques DM) : cible WHP -> routine DM
tbl:    .long   0xec60,B2_V1, 0xebe8,B2_V2, 0xf334,B2_H1, 0xef9c,B2_H2, 0xf3ec,B2_POS
        .long   0x17c0a,B2_OBJ, 0x1d33e,B2_TITLE, TH_LIFE,B2_LIFE, TH_DMG,B2_DMG
        .long   0,0
        .org    0x80
pano:   .incbin "pano.bin"
        .equ    P_SETUP,pano+(0x209766-O)
        .equ    P_DRAW, pano+(0x20992a-O)
        .global B2_V1,B2_V2,B2_H1,B2_H2,B2_POS,B2_INIT,B2_OBJ,B2_TITLE,B2_STAGE,B2_LIFE,B2_DMG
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
| après le chargement du stage (0x10028, à la place des objets de stage WHP) : panorama, puis objets DM (à porter)
B2_OBJ: bra     B2_INIT
| vies de départ en DM (WH2 0x9FEE) : 0x77 chacun, compteur de chutes à 0
B2_LIFE:
        move.b  #0x77,0x600c(%a1)
        move.b  #0x77,0x600d(%a1)
        clr.b   0x6026(%a1)
        rts
| dégâts en DM : barre unique (WH2 0x359F2) — ce que perd la victime (a0), l'attaquant (a3) le gagne ; total 0xEE.
| Dégâts WHP mis à l'échelle 0x77/0xC0 (vie DM WH2 = une vie normale ; vie normale WHP = 0xC0).
| Retour : retenue = victime K.-O. (suite WHP 0x4D9DA), sinon suite WHP 0x4DA18.
B2_DMG: move.b  %d1,0x6a08(%a3)
        move.w  %d2,-(%sp)
        moveq   #0,%d2
        move.b  %d1,%d2
        mulu.w  #0x77,%d2
        addi.l  #0x5f,%d2
        divu.w  #0xc0,%d2
        tst.w   %d2
        bne.s   0f
        moveq   #1,%d2
0:      cmpi.b  #0xff,0x600c(%a3)
        bne.s   1f
        move.b  #1,0x600c(%a3)
        move.b  #0xed,0x600c(%a0)
1:      add.b   %d2,0x600c(%a3)
        bcs.s   8f
        cmpi.b  #0xee,0x600c(%a3)
        bcs.s   3f
8:      move.b  #0xee,0x600c(%a3)
        bra.s   9f
3:      sub.b   %d2,0x600c(%a0)
        bcs.s   9f
        cmpi.b  #0x3c,0x600c(%a0)       | seuil « vie basse » WHP 0x61/0xC0 ramené à l'échelle DM
        bcc.s   4f
        st.b    0x607d(%a0)
4:      move.w  (%sp)+,%d2
        andi.b  #0xfe,%ccr
        rts
9:      move.w  (%sp)+,%d2
        ori.b   #1,%ccr
        rts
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
