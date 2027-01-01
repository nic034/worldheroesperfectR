| Code d'une banque DM : panorama WH2 (0x20950C-0x2099E1, recopié tel quel, tests de $300F neutralisés)
| Même disposition dans toutes les banques DM (les aiguillages de la ROM fixe visent des adresses fixes).
        .equ    O,0x20950c
| variables RAM (regroupées ici : utilisées en d16(a6), a6 = 0x108000)
        .equ    IFLAG,0x105f70          | WH2 $422F
        .equ    INTRO,0x105f0c          | WH2 $4338
        .equ    STRK1,0x105f4f          | séries de victoires (WH2 $6069 du joueur 1 / 2) : octets libres derrière les tampons de barre
        .equ    STRK2,0x105f6f
        .equ    RASOK,0x105f0d
        .equ    TRAPDMG,0x105f09
        .equ    DM_GLIDE,0x105f7a       | vitesse de glisse, un mot par joueur
        .equ    DM_REQ,0x10eb64         | vitesse demandée (WH2 $606A), un mot par joueur ; RAM jamais écrite par WHP en combat
        .equ    DMTIME,0x105f04
        .equ    BARBUF,0x105f10
        .equ    BARTOP,0x105f30
        .equ    BARBOT,0x105f50
        .equ    CNT,0x105f06            | WH2 $4137 : 0 / FF chute (attente) / FE compte / FD compte fini
        .equ    C46,0x105f07            | WH2 $4146
        .equ    C48,0x105f08            | WH2 $4148 : bit du joueur à terre
        .equ    CTIM,0x105f0a           | WH2 $41DC (mot ; octet fort = chiffre du compte écrit par l'arbitre)
        .equ    GETUP,0x105f0e          | état WHP de relevé (essai)
        .section .b2,"ax"
| table du répartiteur TRAP #15 (adresse fixe 0x2F8800 dans toutes les banques DM) : cible WHP -> routine DM
| Garder 0xec60 en tête pour la signature de rirq, puis placer les appels de combat fréquents.
tbl:    .long   0xec60,B2_V1, 0x16078,B2_MOTION, 0x9caa,B2_VBL, 0x1ae4c,dm_no_fast_forward
        .long   0x17c0a,B2_OBJ, TH_TICK,B2_TICK, 0x4d130,B2_REFR, TH_BARS,B2_BARS
        .long   TH_LIFE,B2_LIFE, TH_DMG,B2_DMG, 0xf3ec,B2_POSR, 0xebe8,B2_V2
        .long   0xf334,B2_H2L, 0xef9c,B2_H1L, 0x1d33e,B2_TITLE, TH_TINIT,B2_TINIT
        .long   0xd1c2,B2_AFTPAL, 0x5c4a2,B2_RE, 0x4d2c4,LIFEA
        .long   0xf4ca,B2_LAYI, HRF,B2_INTRO, 0x120e0,B2_RES, THBON,B2_BON, THCIN,B2_CIN
        .long   0x4d9cc,B2_NOFL, 0x10efc,B2_STGMUS, 0x14664,B2_RESULTS_EXIT
        .long   0,0
        .org    0xe0
| points d'entrée à adresse fixe (utilisés par le code WH2 relogé de l'arbitre)
        bra.w   snd_wh2                 | 0x2F88E0 : son WH2 (= WH2 0xAA26)
        bra.w   trap_hit                | 0x2F88E4 : coup de piège (= WH2 0x2C692 / 0x2C71C)
        rts                             | 0x2F88E8 : routines WH2 non portées (étincelle 0x2C724, 0x2C794)
        nop
        bra.w   trbox                   | 0x2F88EC : test de contact (= WH2 0x20410C)
        bra.w   spark                   | 0x2F88F0 : étincelle d'impact (= WH2 0x2C724)
        bra.w   scr_snd                 | 0x2F88F4 : commande de script WH2 0x10 (son WH2), table WHP 0x1573C + 0xF8
        .org    0x100
pano:   .incbin "pano.bin"
        .equ    P_SETUP,pano+(0x209766-O)
        .equ    P_DRAW, pano+(0x20992a-O)
        .global B2_POSR,B2_VBL,B2_V1,B2_V2,B2_H1,B2_H2,B2_POS,B2_INIT,B2_OBJ,B2_TITLE,B2_STAGE,B2_LIFE,B2_DMG,B2_TICK,B2_TINIT,B2_AFTPAL,B2_BARS
        .equ    B2_V1, pano+(0x209546-O)
        .equ    B2_V2, pano+(0x209512-O)
        .equ    B2_H1, pano+(0x209580-O)
        .equ    B2_H2, pano+(0x20963c-O)
        .equ    B2_POS,pano+(0x2097b8-O)
        .even
B2_INIT:
        clr.b   (0x105f70-0x108000)(%a6)                | IFLAG (intro DM)
| pool d'emplacements de sprites des objets WHP (jauges HERO, allocateur 0xF5C4) : base 0x48 (ROM 0x170BC, posée par
| 0xF5A0 juste avant ce crochet) -> 0x52. Les décors WH2 occupent 1-21 et 50-81 ; à partir de 72, les jauges coupaient
| la chaîne de sprites du sol (zone noire). 82-99 est libre dans WH2 : au-dessus du décor, sous les personnages (100+).
        move.w  #0x52,(0x107204-0x108000)(%a6)
        clr.w   (0x10eb40-0x108000)(%a6)                | relais de premier plan (fg.s) : aucun
        clr.l   (DM_REQ-0x108000)(%a6)                  | vitesses demandées (WH2 $606A) des deux joueurs
        move.w  #0x8432,(0x108504-0x108000)(%a6)
        lea     pstruct(%pc),%a0
        jsr     P_SETUP
        moveq   #0,%d0                  | 0 ou 1 : premier ou second stage de la banque
        cmpi.b  #ID0,(0x10b005-0x108000)(%a6)
        beq.s   0f
        moveq   #1,%d0
0:
        moveq   #0,%d1
        moveq   #0x10,%d2
        jsr     P_DRAW
        jsr     RASI                    | WH2 0x20924E : défilement ligne à ligne du sol (timer, code RAM 0x10E900/0x10EA00)
        bsr.w   rinst                   | interruption ligne à ligne remplacée (protégée des écritures VRAM de WHP)
        jsr     RASB
        jsr     RASC
        st      (RASOK-0x108000)(%a6)
        rts
| VBL (WHP 0x9266 jsr 0x9CAA) : partie VBL du défilement ligne à ligne de WH2 (WH2 0x2000BC jsr 0x10E900)
| initialisation de la couche (WHP 0x171D8 jsr 0xF4CA = WH2 0x209164) : variante de ciel tirée au hasard
| comme WH2 0x10FF6 (stages WH2 0x1C : {1,4,5,4} ; WH2 0x16 : {1,4,1,4} ; table BIOS 0xC04200, $206/$207)
B2_LAYI:
        movem.l %d6-%d7/%a4,-(%sp)
        moveq   #0,%d6
        cmpi.b  #0x1c,(0x10b005-0x108000)(%a6)          | WH2 0x1C -> WHP 0x1C
        beq.s   1f
        moveq   #4,%d6
        cmpi.b  #0x18,(0x10b005-0x108000)(%a6)          | WH2 0x16 -> WHP 0x18
        bne.s   9f
1:      lea     0xc04200,%a4
        add.b   (0x10eb61-0x108000)(%a6),%d7            | graine posée à la sortie du sélecteur (enter.s) : WH2 n'y remet pas son compteur
        add.b   (0x108207-0x108000)(%a6),%d7
        andi.w  #0xff,%d7
        move.b  (%a4,%d7.w),%d7
        add.b   (0x108206-0x108000)(%a6),%d7
        move.b  (%a4,%d7.w),%d7
        andi.w  #3,%d7
        lea     vartab(%pc),%a4
        adda.l  %d6,%a4
        move.b  (%a4,%d7.w),%d0
        andi.w  #0xf,%d0
9:      movem.l (%sp)+,%d6-%d7/%a4
        jmp     0xf4ca
vartab: .byte   1,4,5,4,1,4,1,4
| intro du combat DM (site WHP 0x1D1BC : « ROUND n » 0x1D3B6 + « FIGHT » 0x1D4EA) -> lettres DEATH MATCH puis FIGHT! de WH2
| (WH2 0x19F34/0x19F56 -> 0x1A19A). Le contrôleur WHP (0x1D1C6, 0xE0 images) reste ; les lettres WH2 durent 0x78 images et
| libèrent le combat ($4120) : départ retardé pour finir juste avant le contrôleur WHP (entrées des persos WHP conservées).
B2_INTRO:
        st.b    (0x106072-0x108000)(%a6)                | comme WHP 0x1D3E0 (demande par perso, lue en 0x4648C)
        st.b    (0x106172-0x108000)(%a6)
        tst.b   (IFLAG-0x108000)(%a6)
        bne.s   9f
        jsr     0xf8c6
        bne.s   9f
        move.l  #I_DLY,4(%a1)
        move.w  #0x60,0x7e(%a1)
        st.b    (IFLAG-0x108000)(%a6)
        clr.b   (INTRO-0x108000)(%a6)                   | WH2 0x19F56
9:      rts
I_DLY:  subq.w  #1,0x7e(%a5)
        bcc.s   9b
        jmp     INTROW                  | WH2 0x1A19A relogé (a5 = cet objet, comme le contrôleur WH2)
| fin de combat (WHP état 2, 0x11DE2 : jsr 0x120E0 ; bpl -> TRAP #15) : en DM, vainqueur calculé par WHP (copie de 0x12104
| sans son texte), texte de résultat de WH2 (0xC926 relogé ; sa fin pose $3055 comme le texte WHP), puis la suite WHP
| (poses de victoire 0x129E6, état 3). Retour avec N = 0 : l'appelant sort.
B2_RES: move.b  (0x105f07-0x108000)(%a6),%d0            | WH2 0xC33A : C46 = 2 -> attendre les coins ; >= 3 -> délai puis poses
        subq.b  #2,%d0
        beq.w   5f
        bpl.w   6f
        jsr     0x120e0                 | = WH2 0xC852
        bpl.s   9f
        cmpi.b  #0xff,(0x10600c-0x108000)(%a6)
        beq.s   1f
        cmpi.b  #0xff,(0x10610c-0x108000)(%a6)
        beq.s   1f
        move.b  #2,(0x105f07-0x108000)(%a6)             | temps écoulé sans K.-O. : chacun marche vers son coin (B2_PIN)
        bra.s   8f
1:      jsr     RESWIN
        bsr.w   streakup
        jsr     RESTXT
2:      lea     -0x8000(%a6),%a5
        moveq   #0,%d0
        jsr     0x129e6
        lea     -0x7f00(%a6),%a5
        moveq   #1,%d0
        jsr     0x129e6
        st      0x306f(%a6)
        st      0x3057(%a6)
        move.b  #3,0x41da(%a6)
        move.b  #0x5e,0x414b(%a6)       | WH2 (état 3) : on attend la fin du texte (~95 images) avant le bonus
        jsr     0x45fd4
8:      andi    #0,%ccr
9:      rts
| Time Over: assign corners by actual spatial order, not player identity.
| Crossed fighters otherwise push against each other indefinitely.
5:      move.w  (0x100002-0x108000)(%a6),%d0
        cmp.w   (0x100102-0x108000)(%a6),%d0
        bls.s   .Lres_left
        move.w  (0x100102-0x108000)(%a6),%d0
.Lres_left:
        move.w  0x4104(%a6),%d1
        addi.w  #0x800,%d1
        cmp.w   %d1,%d0
        bhi.s   8b
        move.w  (0x100102-0x108000)(%a6),%d0
        cmp.w   (0x100002-0x108000)(%a6),%d0
        bcc.s   .Lres_right
        move.w  (0x100002-0x108000)(%a6),%d0
.Lres_right:
        move.w  0x4106(%a6),%d1
        addi.w  #0xf800,%d1
        cmp.w   %d1,%d0
        bcs.s   8b
        jsr     RESWIN                  | vainqueur et texte (WH2 0xC876), drapeau de l'arbitre (C46 = 3)
        bsr.w   streakup
        jsr     RESTXT
        move.b  #3,(0x105f07-0x108000)(%a6)
        move.w  #0x40,(0x105f78-0x108000)(%a6)
6:      subq.w  #1,(0x105f78-0x108000)(%a6)
        bcc.s   8b
        bra.w   2b
| séries de victoires (WH2 0xC9F8 / 0xCA48, après le texte de résultat) : le gagnant ajoute 1 (saturé à 0xFF), le perdant
| repart à 0 ; égalité : rien. WHP n'a pas $6069 ; $4130 (WHP 0x12104) : 1 = joueur 1 perdant, 2 = joueur 2 perdant.
streakup:
        move.b  0x4130(%a6),%d0
        andi.b  #3,%d0
        beq.s   9f
        cmpi.b  #3,%d0
        beq.s   9f
        cmpi.b  #1,%d0
        bne.s   1f
        clr.b   (STRK1-0x108000)(%a6)
        addq.b  #1,(STRK2-0x108000)(%a6)
        bcc.s   9f
        st      (STRK2-0x108000)(%a6)
        rts
1:      clr.b   (STRK2-0x108000)(%a6)
        addq.b  #1,(STRK1-0x108000)(%a6)
        bcc.s   9f
        st      (STRK1-0x108000)(%a6)
9:      rts
| bonus (WHP état 4, 0x11E3A : clr $3056 ; jsr 0x12ADA -> TRAP #15 th_bon) : en DM, bonus de WH2 (0xCAC0 relogé, appelé à
| chaque image comme l'état 4 de WH2 ; NO BONUS si l'ordinateur gagne, sinon LIFE/TIME/TOTAL ajoutés au score), puis
| les 0x80 images de l'état 5 de WH2 ; $3056 posé à la fin (attendu par l'état 5 de WHP).
B2_BON: clr.b   0x3056(%a6)
        clr.w   (0x105f72-0x108000)(%a6)                | WH2 $41DC/$41DD (privés)
        jsr     0xf8c6
        bne.s   8f
        move.l  #bon_obj,4(%a1)
        clr.w   0x7e(%a1)
        rts
8:      st      0x3056(%a6)
        rts
bon_obj: tst.w  0x7e(%a5)
        bne.s   2f
        jsr     BONW
        bne.s   9f
        move.w  #0x80,0x7e(%a5)
        st      0x3409(%a6)
9:      rts
2:      subq.w  #1,0x7e(%a5)
        bne.s   9b
        st      0x3056(%a6)
        clr.b   0x28(%a5)
        rts
| étincelle d'impact d'un piège (WH2 0x2C724) : a0 = joueur touché. Objet de la réserve des effets (WH2 0x20B92E = WHP 0xF7A8),
| script d'images 0x59C4-0x59D0 (délai 4), placé au-dessus du joueur d'après la hauteur de son image (octet 5 de l'en-tête).
spark:  movem.l %a0/%a5,-(%sp)
        jsr     0xf7a8
        movem.l (%sp)+,%a0/%a5
        bne.s   9f
        move.l  #sp_obj,4(%a1)
        move.b  #0x7c,0x28(%a1)
        move.l  #sp_scr,0x78(%a1)
        movem.w 0(%a0),%d0-%d1
        addi.w  #0x400,%d1
        tst.b   0x21(%a0)
        bpl.s   1f
        subi.w  #0x800,%d1
1:      lea     0x262800,%a2
        move.w  8(%a0),%d2
        movea.l (%a2,%d2.w),%a2
        move.b  5(%a2),%d2
        addq.b  #1,%d2
        andi.w  #0xff,%d2
        lsl.w   #8,%d2
        lsl.w   #2,%d2
        add.w   %d2,%d0
        movem.w %d0-%d1,0(%a1)
9:      rts
sp_scr: .word   0x59c4,0x0004,0x0000,0x0001,0x0002,0x0003,0xffff
sp_obj: movea.l 0x78(%a5),%a0           | WH2 0x357BE
        jsr     0x13102
        bpl.s   1f
        clr.b   0x28(%a5)
1:      rts
| IA en DM (WH2 : dans la routine d'errance de chaque perso, 0x210D96/0x210DB8/0x210E44/0x210E66 et suivantes) :
| marche à droite seulement si x < 0x8000, à gauche si x >= 0x6000 ; saut à droite si x < 0x7000, à gauche si x >= 0x7000.
| WHP n'a pas cette routine : son IA joue des motifs (WHP 0x201C36). Équivalent retenu : les motifs faits uniquement de
| déplacements (aucun coup, aucun bouton : marcher / sauter en avant ou en arrière), filtrés sur l'entrée absolue (après
| retournement selon le sens du perso). Bloqué -> aucune entrée pour cette étape. Branché par la copie de la zone haute WHP
| des banques DM (0x201CA8 : move.b d0,$6406(a5) ; cmp.b $6407(a5),d0 -> jmp B2_AIF), donc seulement en DM.
B2_AIF: movem.l %d1-%d2/%a1,-(%sp)
        move.b  %d0,%d1
        andi.b  #0xf0,%d1
        bne.s   9f
        tst.b   %d0
        beq.s   9f
        moveq   #0,%d1                  | début du motif : a0 - 3 - 4 x étape
        move.b  0x6402(%a5),%d1
        lsl.w   #2,%d1
        movea.l %a0,%a1
        suba.w  %d1,%a1
        subq.l  #3,%a1
        moveq   #15,%d2
1:      move.w  (%a1),%d1
        bmi.s   2f
        bne.s   9f                      | coup spécial dans le motif
        move.b  2(%a1),%d1
        andi.b  #0xf0,%d1
        bne.s   9f                      | bouton dans le motif
        addq.l  #4,%a1
        dbra    %d2,1b
2:      move.w  2(%a5),%d1              | x du perso
        cmpi.b  #8,%d0
        bne.s   3f
        cmpi.w  #0x8000,%d1
        bcc.s   8f
        bra.s   9f
3:      cmpi.b  #4,%d0
        bne.s   4f
        cmpi.w  #0x6000,%d1
        bcs.s   8f
        bra.s   9f
4:      cmpi.b  #9,%d0
        bne.s   5f
        cmpi.w  #0x7000,%d1
        bcc.s   8f
        bra.s   9f
5:      cmpi.b  #5,%d0
        bne.s   9f
        cmpi.w  #0x7000,%d1
        bcs.s   8f
        bra.s   9f
8:      moveq   #0,%d0
9:      movem.l (%sp)+,%d1-%d2/%a1
        move.b  %d0,0x6406(%a5)
        cmp.b   0x6407(%a5),%d0
        jmp     0x201cb0
| déplacements imposés de WH2 (0x1FCA8, appelé après l'IA dans la mise à jour de chaque joueur ; WHP l'a retiré) :
| pendant le compte (C46 = 1), le joueur debout saute vers le coin opposé au joueur à terre, puis C46 = 0 ;
| au temps écoulé (C46 = 2), chacun marche vers son coin. Les entrées sont déjà effacées ($4120). Branché par le vecteur
| 0x200000 de la copie de la zone haute WHP des banques DM (jmp 0x200292 -> jmp B2_PIN).
B2_PIN: jsr     0x200292
        move.w  0x60da(%a5),%d0         | pose du coin (état 0x17) : quitter dès la fin du compte, vers la garde WHP (état 4),
        sub.w   0x64(%a5),%d0           | sinon la pose de victoire n'est jamais lancée (gestionnaire 0x348C4 tant que $4120)
        cmpi.w  #0x17,%d0
        bne.s   0f
        cmpi.b  #0xfe,(0x105f06-0x108000)(%a6)
        beq.s   0f
        movem.l %d0-%d7/%a0-%a6,-(%sp)
        move.w  #4,0x66(%a5)
        jsr     0x38778
        movem.l (%sp)+,%d0-%d7/%a0-%a6
0:      move.b  (0x105f07-0x108000)(%a6),%d0
        beq.s   9f
        cmpi.b  #0xff,0x600c(%a5)
        beq.s   9f
        subq.b  #2,%d0
        bmi.s   5f
        bne.s   9f
        move.w  0(%a5),%d0              | C46 = 2 : au sol, marcher vers son coin
        cmp.w   0x4102(%a6),%d0
        bhi.s   9f
        move.w  2(%a5),%d0              | nearest outer corner; tie: P1 left
        tst.b   0x6005(%a5)
        bne.s   .Lpin_p2
        cmp.w   (0x100102-0x108000)(%a6),%d0
        bhi.s   1f
        bra.s   .Lpin_left
.Lpin_p2:
        cmp.w   (0x100002-0x108000)(%a6),%d0
        bcc.s   1f
.Lpin_left:
        move.w  0x4104(%a6),%d0
        addi.w  #0x480,%d0
        cmp.w   2(%a5),%d0
        bhi.s   9f
        move.b  #4,0x6000(%a5)
        rts
1:      move.w  0x4106(%a6),%d0
        addi.w  #0xfb80,%d0
        cmp.w   2(%a5),%d0
        bcs.s   9f
        move.b  #8,0x6000(%a5)
9:      rts
5:      move.w  0(%a5),%d0              | C46 = 1 : au sol, sauter vers le coin opposé au joueur à terre
        cmp.w   0x4102(%a6),%d0
        bhi.s   9b
        lea     -0x8000(%a6),%a0
        tst.b   0x6005(%a5)
        bne.s   6f
        lea     -0x7f00(%a6),%a0
6:      move.w  0x4104(%a6),%d0
        add.w   0x4106(%a6),%d0
        roxr.w  #1,%d0
        move.b  #9,0x6000(%a5)
        cmp.w   2(%a0),%d0
        bcc.s   7f
        move.b  #5,0x6000(%a5)
        move.w  0x4104(%a6),%d0
        addi.w  #0x480,%d0
        cmp.w   2(%a5),%d0
        bhi.s   8f
        rts
7:      move.w  0x4106(%a6),%d0
        addi.w  #0xfb80,%d0
        cmp.w   2(%a5),%d0
        bcs.s   8f
        rts
8:      clr.b   (0x105f07-0x108000)(%a6)                | arrivé au coin : WH2 0x1FD6C-0x1FD76 puis 0x2580E (pose 0x12 de WH2 = état WHP 0x17,
        clr.b   0x6000(%a5)             | vitesses et déplacements imposés effacés)
        clr.b   0x6001(%a5)
        clr.l   0xc(%a5)
        clr.l   0x10(%a5)
        movem.l %d0-%d7/%a0-%a6,-(%sp)
        move.w  #0x17,0x66(%a5)
        jsr     0x38778                 | = WH2 0x23C56 : état $66
        movem.l (%sp)+,%d0-%d7/%a0-%a6
        rts
| entrée de l'ordinateur pendant $4120 (WHP 0x3A822 la met à 0) : WH2 impose des déplacements (0x1FCA8) pendant le compte
| (C46 = 1) et au temps écoulé (C46 = 2), y compris pour l'ordinateur : Z = 1 (entrée gardée) dans ces deux cas.
| K.-O. (WHP 0x4D9EA : éclair de palette, banque de palettes 1 pendant 0x20 images) : absent du K.-O. DM de WH2
B2_NOFL: rts

| musique du combat DM. WHP 0x10EFC (site 0x101FE, début du round) envoie « fc » + musique du stage lue dans une
| table indexée par $3005 ; pour les stages DM la table donne 0xFF, d'où « fc ff » (tous les sons arrêtés, combat sans
| musique). En DM : la piste de WH2 (au début du combat WH2 envoie « ff fc <piste> »), par « fc » + préfixe 0x04 +
| piste (table alternative de WH2, rejouée par l'extension Z80, qui arrête la musique de WHP en cours).
| Même condition d'envoi que WHP ($4121 = 1). Le « ff » de WH2 n'est pas repris : il couperait les voix en cours.
| Stages WHP -> WH2 : 0x15=0x12, 0x16=0x13, 0x17=0x15, 0x18=0x16, 0x19=0x17, 0x1A=0x19, 0x1B=0x1A, 0x1C=0x1C ;
| pistes envoyées par WH2 au début du combat (relevé MAME) : 0x12/0x16/0x1A -> 28, 0x13/0x17 -> 1D, 0x15/0x19 -> 50,
| 0x1C -> 16.
B2_STGMUS:
        cmpi.b  #1,0x4121(%a6)
        bne.s   9f
        moveq   #0,%d0
        move.b  0x3005(%a6),%d0
        subi.b  #0x15,%d0
        cmpi.b  #7,%d0
        bhi.s   9f
        bra.s   mussend
9:      rts
| d0 = stage WHP - 0x15 (0 à 7)
mussend: movem.l %d0-%d1,-(%sp)
        move.b  mustab(%pc,%d0.w),%d1
        move.w  #0xfc,%d0
        jsr     0x10d7c
        moveq   #4,%d0
        jsr     0x10d7c
        move.b  %d1,%d0
        jsr     0x10d7c
        movem.l (%sp)+,%d0-%d1
        rts
mustab: .byte   0x28,0x1d,0x50,0x28,0x1d,0x50,0x28,0x16
        .even

| Caméra horizontale (WHP 0x16A86/0x16AF6 : $3010 compte les pas d'un pixel, ±160).
| Mesuré sous MAME (compteur du panorama $21A) : WH2 fait défiler ses arènes DM jusqu'à ±160 pixels, sauf la cage
| WH2 0x1C dont la caméra reste fixe (0). WHP R la faisait défiler : colonnes du panorama que WH2 n'affiche jamais
| (sol noir, piliers de la cage coupés). Sur 0x1C seulement, le pas est refusé : $3010 rétabli, d0=0, la boucle
| de WHP s'arrête sans déplacer la caméra. (Les pièges des autres stages dépendent du compteur à ±159 : ne pas brider.)
B2_H2L: cmpi.b  #0x1c,0x3005(%a6)
        bne.w   B2_H2
        addq.w  #1,0x3010(%a6)          | $3010 déjà décrémenté par l'appelant
        moveq   #0,%d0
        rts
B2_H1L: cmpi.b  #0x1c,0x3005(%a6)
        bne.w   B2_H1
        subq.w  #1,0x3010(%a6)
        moveq   #0,%d0
        rts
B2_CIN: cmpi.b  #1,(0x105f07-0x108000)(%a6)
        beq.s   9f
        cmpi.b  #2,(0x105f07-0x108000)(%a6)
        beq.s   9f
        tst.b   0x4120(%a6)
9:      rts
| Ordre : WH2 appelle 0x10E900 en tête de son VBL (0x2000BC), ce qui reprogramme le timer et remet le pointeur de table ;
| la position de départ de la couche (0x2097B8) est écrite plus tard. Ici l'appel vient tard dans le VBL de WHP : les
| interruptions ligne à ligne de l'image précédente tournent encore. Si le X de départ était écrit avant la
| reprogrammation, une interruption en retard le remplaçait par une valeur du sol : tout le haut de l'image suivante
| était décalé (une image sur deux sur l'usine). D'où : interruptions masquées, timer reprogrammé d'abord,
| interruption en attente acquittée, puis X de départ.
B2_VBL: tst.b   RASOK
        beq.s   1f
        move.w  %sr,-(%sp)
        ori.w   #0x0700,%sr
        jsr     0x10e900                | WH2 0x2000BC : timer et pointeur de table du sol
        move.w  #2,0x3c000c             | interruption ligne à ligne en attente : acquittée
        move.l  72(%sp),%d0             | PC interrompu (VBL WHP 0x9240 : 8 + 56 octets empilés, retour du TRAP, SR ci-dessus)
        jsr     0x10ea80+(vrbusy-rirq)  | copie en RAM (même test que l'interruption ligne à ligne)
        bne.s   3f                      | boucle principale au milieu d'écritures VRAM
        jsr     B2_POS(%pc)                  | WH2 0x2097B8 : X/Y de départ de la couche
        jsr     FGVBL                   | premier plan de WH2 : positions recopiées pendant le VBL (fg.s)
2:      move.w  (%sp)+,%sr
1:      jmp     0x9caa
| boucle principale au milieu d'écritures VRAM : si son adresse VRAM se déduit de ses registres (rsaddr ; d0, d2, d3
| sauvés par le VBL de WHP en 8, 16, 20), écritures puis adresse remise ; sinon rien (l'image garde la position
| de départ de l'image précédente).
3:      tst.w   72(%sp)
        bne.s   2b
        movem.l %d2-%d3,-(%sp)
        moveq   #0,%d0
        move.w  8+74(%sp),%d0
        move.w  8+8(%sp),%d1
        move.w  8+16(%sp),%d2
        move.w  8+20(%sp),%d3
        bsr.w   rsaddr
        movem.l (%sp)+,%d2-%d3
        cmpi.l  #-1,%d0
        beq.s   2b
        move.l  %d0,-(%sp)
        jsr     B2_POS(%pc)
        jsr     FGVBL
        move.l  (%sp)+,%d0
        bmi.s   2b
        move.w  %d0,0x3c0000            | adresse de la boucle principale remise
        bra.s   2b
| position de la caméra (WHP 0xF3EC) : puis table du sol recalculée (WH2 0x2093F2 après chaque défilement) et recopiée (0x2094B2)
B2_POSR:
        jsr     B2_POS(%pc)
        tst.b   RASOK
        beq.s   1f
        jsr     RASB
        jsr     RASC
1:      rts
| Cage (WHP 0x1C = WH2 0x1C) : effet de décor WH2 n° 1 (WH2 0x1109C, $3032 = 1) = la ville défile d'une ligne par image
| (ascenseur), couche a6+8, WH2 0x208C3C. WHP a la même routine en 0xEFA2 ; seule différence, son drapeau $301C(a5)
| (= $3024 pour a6+8) au lieu de $3030(a6) : nul dans WH2 pour ce stage, mis à 1 par WHP ici (sinon rangées 32 lignes plus
| haut) -> forcé à 0 le temps de l'appel. Appelé à chaque image par le répartiteur d'effets de WHP 0x17258 (entrée 0x1C de
| la table 0x17268, P1). 0xEFA2 est dans la plage protégée de l'interruption ligne à ligne (0xEAD0-0xFB00).
B2_CAGE:
        move.b  0x3024(%a6),-(%sp)
        clr.b   0x3024(%a6)
        jsr     0xefa2
        move.b  (%sp)+,0x3024(%a6)
        rts
| après le chargement du stage (0x10028, à la place des objets de stage WHP) : panorama, puis objets DM (à porter)
B2_OBJ: clr.l   (CNT-0x108000)(%a6)                     | CNT, C46, C48, (libre)
        clr.l   (CTIM-0x108000)(%a6)                    | CTIM, INTRO
        bsr     B2_INIT
        move.l  trapv(%pc),%d0          | pièges du stage (WH2 0x2A080), gestionnaire relogé dans la banque
        cmpi.b  #ID0,(0x10b005-0x108000)(%a6)
        beq.s   1f
        move.l  trapv+4(%pc),%d0
1:      tst.l   %d0
        beq.s   2f
        movea.l %d0,%a0
        jsr     (%a0)
2:      jmp     REFE                    | arbitre (WH2 0xBCE0 -> 0x4F8E6)
trapv:  .long   TRAP0,TRAP1
| Contact piège : garder les boîtes de joueur WHP et les limites Y de WH2.
trbox:  clr.l   -0xdc0(%a6)
        cmpi.w  #0xfc00,2(%a5)
        bcs.s   1f
        moveq   #0,%d6
        rts
1:      movem.l %d1-%d4,-(%sp)          | boîte du piège, modifiée par le moteur
2:      jsr     0xac84
        beq.s   5f
        cmpi.w  #0xf800,2(%a0)         | WH2 0x204350 : limite X de la cible
        bcs.s   4f
        subq.w  #1,%d0                 | d0 = nombre de candidats restants moins un
        bcs.s   3f
        lea     0x80(%a0),%a0
        movem.l (%sp),%d1-%d4
        bra.s   2b
3:      moveq   #0,%d6
4:      tst.w   %d6                    | rétablir Z avant le retour
5:      lea     16(%sp),%sp
        rts
| vies de départ en DM (WH2 0x9FEE) : 0x77 chacun, compteur de chutes à 0
B2_LIFE:
        move.b  #0x77,0x600c(%a1)
        move.b  #0x77,0x600d(%a1)
        clr.b   0x6026(%a1)
        rts
| dégâts en DM : barre unique (WH2 0x359F2) — ce que perd la victime (a0), l'attaquant (a3) le gagne ; total 0xEE.
| Dégâts WHP mis à l'échelle 0x77/0xC0 (vie DM WH2 = une vie normale ; vie normale WHP = 0xC0).
| Retour : retenue = victime K.-O. (suite WHP 0x4D9DA), sinon suite WHP 0x4DA18.
| minuterie DM (WH2 : mot BCD 0x0200, 3 chiffres). Mot DM en DMTIME ; l'octet WHP $4109 suit
| min(temps, 99) pour le code WHP qui le lit (IA, test « moins de 14 s »…).
B2_TINIT:
        move.w  #0x0200,(DMTIME-0x108000)(%a6)
        move.b  #0x99,0x4109(%a6)
        movem.l %d0-%d7/%a0-%a2,-(%sp)
        bsr.w   fixpal
        bsr.w   disp3
        movem.l (%sp)+,%d0-%d7/%a0-%a2
        rts
| après la pose des palettes du stage (site 0x100A4 : jsr 0xD1C2, juste après 0x1008E/0x1009E)
B2_AFTPAL:
        jsr     0xd1c2
        movem.l %d0-%d7/%a0-%a2,-(%sp)
        bsr.w   fixpal
        movem.l (%sp)+,%d0-%d7/%a0-%a2
        rts
| barre de vie unique (WH2 0x2CAA4) : construction recopiée telle quelle (lit la vie affichée du joueur 1,
| -$1FF3(a6)), puis impression sur 2 lignes avec traduction des codes de caractères WH2 vers les
| emplacements de la S-ROM de WHP qui reçoivent les dessins de WH2 (haut : 0x4xx, bas : 0xAxx), palette E.
B2_BARS:
        movem.l %d0-%d7/%a0-%a5,-(%sp)
        lea     (BARBUF-0x108000)(%a6),%a0
        .incbin "barbuild.bin"          | WH2 0x2CAAA-0x2CB41 (fin des branches = étiquette suivante)
barprint:
        cmpi.b  #2,0x3004(%a6)          | comme les barres de WHP (0x454F2) : affichée seulement en combat ; sinon la
        .if     ID0 == 0x15
        bne.s   9f
        .else
        bne.w   9f
        .endif                          | ne pas redessiner la barre sur l'écran de continuation
        lea     (BARBUF-0x108000)(%a6),%a0
        lea     (BARTOP-0x108000)(%a6),%a1
        lea     bartab(%pc),%a2
        sf      %d5
        bsr.s   bartr
        move.w  #0x70a5,%d0
        tst.b   0x340f(%a6)
        beq.s   1f
        subq.w  #2,%d0
1:      lea     (BARTOP-0x108000)(%a6),%a0
        move.w  #0xe400,%d1
        .if     ID0 == 0x15
        move.w  %d0,-(%sp)              | départ de la rangée haute ; bartr écrase d0 avant la rangée basse
        .endif
        bsr.s   barrow
        lea     (BARBUF-0x108000)(%a6),%a0
        lea     (BARBOT-0x108000)(%a6),%a1
        lea     bartab+64(%pc),%a2
        st      %d5
        bsr.s   bartr
        .if     ID0 == 0x15
        move.w  (%sp)+,%d0
        addq.w  #1,%d0                  | même décalage miroir que la rangée haute
        .else
        move.w  #0x70a6,%d0
        tst.b   0x340f(%a6)
        beq.s   2f
        subq.w  #2,%d0
2:
        .endif
        lea     (BARBOT-0x108000)(%a6),%a0
        move.w  #0xea00,%d1
        bsr.s   barrow
        .if     ID0 == 0x15
        clr.b   (0x106072-0x108000)(%a6) | le statut WHP recouvrirait la barre DM en FIX
        clr.b   (0x106172-0x108000)(%a6)
        .endif
9:      movem.l (%sp)+,%d0-%d7/%a0-%a5
        jmp     0x45668
| impression d'une ligne de 30 caractères (a0) en d0, attribut d1 : un caractère à la fois, colonne suivante
| = +0x20 (comme les barres de WHP 0x4562E ; WHP 0xD388 avance d'une ligne quand on lui donne un compte)
barrow: moveq   #29,%d7
5:      movem.l %d0-%d1/%d7/%a0,-(%sp)
        moveq   #0,%d2
        jsr     0xd388
        movem.l (%sp)+,%d0-%d1/%d7/%a0
        addq.l  #1,%a0
        addi.w  #0x20,%d0
        dbra    %d7,5b
        rts
| traduction de 30 codes (a0) -> (a1) par la table a2 (index code - 0x60) ; d5 <> 0 : ligne du bas, code + 0x10 (WH2 0x2CB66)
bartr:  moveq   #29,%d3
3:      moveq   #0,%d0
        move.b  (%a0)+,%d0
        tst.b   %d5
        beq.s   4f
        addi.b  #0x10,%d0
4:      subi.w  #0x60,%d0
        move.b  (%a2,%d0.w),(%a1)+
        dbra    %d3,3b
        clr.b   (%a1)
        rts
bartab: .incbin "bartab.bin"            | 64 octets haut + 64 octets bas
| palette de texte 13 (libre en combat WHP, mesuré) = palette 6 de WH2 (chiffres de la minuterie DM),
| rangée dans l'emplacement DM 62 du stage ; inscrite dans la table des palettes WHP (0xB5F2) puis copiée (0xB606)
fixpal: moveq   #0,%d1
        cmpi.b  #ID0,(0x10b005-0x108000)(%a6)
        beq.s   0f
        moveq   #1,%d1
0:      lsl.w   #6,%d1
        addi.w  #0x43e,%d1
        move.w  %d1,-(%sp)
        moveq   #0xd,%d0
        moveq   #1,%d2
        jsr     0xb5f2
        move.w  (%sp)+,%d1
        move.w  %d1,-(%sp)
        moveq   #0xd,%d0
        moveq   #1,%d2
        jsr     0xb606
        move.w  (%sp)+,%d1              | palette de texte E = palette 1 de WH2 (barre unique), emplacement 61
        subq.w  #1,%d1
        move.w  %d1,-(%sp)
        moveq   #0xe,%d0
        moveq   #1,%d2
        jsr     0xb5f2
        move.w  (%sp)+,%d1
        move.w  %d1,-(%sp)
        moveq   #0xe,%d0
        moveq   #1,%d2
        jsr     0xb606
        move.w  (%sp)+,%d1              | palettes des objets DM de WH2 (arbitre 0x77, chiffres 7, BANG 0x5C, lettres 8)
        subi.w  #61-48,%d1              | emplacements 48-52 -> palettes 0xF0-0xF4 (0x35 : étincelle)
        move.w  %d1,-(%sp)
        move.w  #0xf0,%d0
        moveq   #5,%d2
        jsr     0xb5f2
        move.w  (%sp)+,%d1
        move.w  #0xf0,%d0
        moveq   #5,%d2
        jmp     0xb606
B2_TICK:                                | WH2 0xBAEA : décompte BCD sur 16 bits
        lea     (DMTIME+2-0x108000)(%a6),%a0
        move.w  #1,-(%sp)
        lea     2(%sp),%a1
        andi.b  #0xef,%ccr
        sbcd    -(%a1),-(%a0)
        sbcd    -(%a1),-(%a0)
        addq.l  #2,%sp
        move.b  (DMTIME+1-0x108000)(%a6),%d0
        tst.b   (DMTIME-0x108000)(%a6)
        beq.s   1f
        move.b  #0x99,%d0
1:      move.b  %d0,0x4109(%a6)
        move.b  0x30c5(%a6),0x3009(%a6)
        bsr.w   disp3
        tst.w   (DMTIME-0x108000)(%a6)
        rts
disp3:                                  | WH2 0xBBD8 : 3 petits chiffres, couche texte 0x7263, palette 6
        move.w  #0x7263,%d0
        tst.b   0x340f(%a6)
        beq.s   1f
        subq.w  #2,%d0
1:      move.w  %d0,-(%sp)
        lea     (DMTIME-0x108000)(%a6),%a0
        lea     0x41e0(%a6),%a1
        moveq   #4,%d1
        bsr.s   bcd2asc
        move.w  (%sp)+,%d0
        lea     0x41e1(%a6),%a0
        move.w  #0xd000,%d1               | WH2 : palette 6 ; ici palette 13 chargée avec la palette 6 de WH2
        jmp     0x13ec0                 | WH2 0xE020 = WHP 0x13EC0 (apparié à l'identique)
bcd2asc: .incbin "bcd2asc.bin"          | WH2 0xDEAC-0xDEE3 recopié tel quel (autonome)
        .even
B2_DMG: move.b  %d1,0x6a08(%a3)
        move.w  %d2,-(%sp)
        moveq   #0,%d2
        move.b  (TRAPDMG-0x108000)(%a6),%d2
        beq.s   5f
        clr.b   (TRAPDMG-0x108000)(%a6)
        tst.b   0x410a(%a6)             | WH2 0x359E4 : pas de transfert en stage bonus
        bne.w   4f
        btst    #7,0x60d6(%a0)           | WH2 0x35852 : priorité aux paliers de vie
        bne.s   .Ltrap_life_tiers
        btst    #5,0x60e3(%a3)           | WH2 $60E2 est un octet, WHP $60E2 un mot
        beq.s   0f
        moveq   #6,%d2
        bra.s   0f
.Ltrap_life_tiers:                      | WH2 0x348D2 : mêmes valeurs pour les 16 entrées
        moveq   #1,%d2
        cmpi.b  #0x1d,0x600c(%a0)
        bls.s   0f
        moveq   #2,%d2
        cmpi.b  #0x3a,0x600c(%a0)
        bls.s   0f
        moveq   #3,%d2
        cmpi.b  #0x57,0x600c(%a0)
        bls.s   0f
        moveq   #4,%d2
        bra.s   0f
5:      move.b  %d1,%d2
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
| choix du stage DM (appelé par le crochet de stage depuis la banque DM active) :
| comme WH2 0xAD6A : stage = personnage adverse + 0x10 (table WH2 -> id WHP), 1 joueur = adversaire ordinateur ;
| 2 joueurs = personnage du joueur sans série de victoires (WH2 0xAD92 ; séries STRK1/STRK2 tenues par streakup) ;
| personnage sans stage DM dans WH2 (Jack, Ryofu, Zeus, Neo-Dio, Gokuu) -> stage aléatoire (décision de Nicolas).
| retour d0.w = banque DM du stage
B2_STAGE:
        clr.b   (RASOK-0x108000)(%a6)
        | Les stages 0x17/0x18 peuvent laisser dans $10EB0C un classificateur
        | raster propre a leur banque. Restaurer l'adresse native avant que
        | st_hook ne commute vers la prochaine banque : une IRQ peut survenir
        | avant l'installation du classificateur de celle-ci.
        | Seul le stage 0x15 ecrit DM_GLIDE et son B2_STAGE l'efface avant de
        | quitter sa banque : il reste donc nul dans les stages 0x17/0x18.
        | d0 est initialise par st_hook puis recharge sur chaque sortie.
        .if     ID0 == 0x17
        move.w  #0x9e3e,(0x10eb0e-0x108000)(%a6)
        .elseif ID0 == 0x18
        move.w  #0x9e3e,(0x10eb0e-0x108000)(%a6)
        .else
        clr.l   (DM_GLIDE-0x108000)(%a6)
        moveq   #0,%d0                  | (essai) stage DM imposé : 0x105F7E = 0xA5, 0x105F7F = n° de stage WHP
        .endif
        cmpi.b  #0xa5,(0x105f7e-0x108000)(%a6)
        bne.s   0f
        move.b  (0x105f7f-0x108000)(%a6),%d0
        bra.s   2f
0:      lea     (0x106104-0x108000)(%a6),%a0            | joueur 2 (personnage + 1 en $6004)
        move.b  (0x10b408-0x108000)(%a6),%d0            | joueurs en jeu : bit 0 = joueur 1, bit 1 = joueur 2
        btst    #0,%d0
        bne.s   6f
        clr.b   (STRK1-0x108000)(%a6)                   | WH2 0xAC84 : un joueur absent perd sa série
6:      btst    #1,%d0
        bne.s   7f
        clr.b   (STRK2-0x108000)(%a6)
7:      cmpi.b  #2,%d0                  | seul le joueur 2 en jeu -> adversaire = joueur 1
        bne.s   8f
        lea     (0x106004-0x108000)(%a6),%a0
8:      cmpi.b  #3,%d0                  | 2 joueurs (WH2 0xAD92) : personnage du joueur sans série de victoires
        bne.s   1f
        tst.b   (STRK1-0x108000)(%a6)                   | série du joueur 1 (ou deux séries, cas que WH2 laisse sans changement) : joueur 2
        bne.s   1f
        tst.b   (STRK2-0x108000)(%a6)
        beq.s   1f                      | aucune série : joueur 2
        lea     (0x106004-0x108000)(%a6),%a0            | série du joueur 2 seule : personnage du joueur 1
1:      | Les trois combattants debloques n'ont pas de decor DM attitre.
        | Tirage natif si l'un des deux participe, en solo comme en versus.
        cmpi.b  #17,(0x106004-0x108000)(%a6)
        bcc.s   3f
        cmpi.b  #17,(0x106104-0x108000)(%a6)
        bcc.s   3f
        moveq   #0,%d0
        move.b  (%a0),%d0
        subq.b  #1,%d0
        cmpi.b  #14,%d0
        bcc.s   3f
        move.b  stagetab(%pc,%d0.w),%d0
2:      move.b  %d0,(0x10b005-0x108000)(%a6)
        subi.b  #0x15,%d0
        ext.w   %d0
        move.b  banktab(%pc,%d0.w),%d0  | banque DM du stage
        rts
banktab: .incbin "banktab.bin"
        .even
3:      jsr     0x1375a
        andi.w  #7,%d0
        addi.b  #0x15,%d0
        bra.s   2b
stagetab: .incbin "stagetab.bin"
        .even
stage_selector_end:
pstruct: .long  0,0,0,0,pairs
        .word   0x0032,0
pairs:  .long   PB0,PA0,PB1,PA1

| ===================== Règle du K.-O. du Deathmatch (WH2) =====================
| WH2 0xC02E (fin de round DM), 0xC268 (chute), 0xC4A0 (compte), 0x2559A (se relever), 0xC570-0xC686 (chiffres, BANG!)
| appelé à la place de jsr 0x5C4A2 (0x11C96, objet de fin de round WHP) : en DM, pas d'événements de stage WHP
B2_RE:  tst.b   (0x105f0f-0x108000)(%a6)                | (essai) coup de piège demandé
        beq.s   0f
        clr.b   (0x105f0f-0x108000)(%a6)
        lea     -0x7f00(%a6),%a0
        move.w  #0x413,%d0
        bsr.w   trap_hit
0:      tst.b   (CNT-0x108000)(%a6)
        bne.w   cnt_run
        tst.b   0x41da(%a6)
        beq.s   0f
        move.b  #0x40,0x4121(%a6)       | séquence de fin WHP : un seul round en DM (WH2) -> branche « dernier round » de 0x11E68
        rts
0:
        lea     -0x8000(%a6),%a0        | WH2 0xC268 : un joueur vient de tomber (vie 0xFF)
        moveq   #0,%d0
        cmpi.b  #0xff,0x600c(%a0)
        beq.s   1f
        lea     -0x7f00(%a6),%a0
        moveq   #1,%d0
        cmpi.b  #0xff,0x600c(%a0)
        bne.s   9f
1:      clr.b   (C46-0x108000)(%a6)
        clr.b   (C48-0x108000)(%a6)
        bset    %d0,(C48-0x108000)(%a6)
        addq.b  #1,0x6026(%a0)          | chutes
        st      (CNT-0x108000)(%a6)
        st      0x4120(%a6)
        clr.b   0x6027(%a0)
        move.w  #0x280,(CTIM-0x108000)(%a6)
        movem.l %d0-%d7/%a0-%a5,-(%sp)
        jsr     0x45fd4                 | WH2 0x2D02C
        movem.l (%sp)+,%d0-%d7/%a0-%a5
        .global cpu_getup_skip
cpu_getup_skip:
skip:   addq.l  #4,%sp                  | machine de fin de round WHP sautée (pas de K.-O. WHP)
9:      rts
| Projection au sol après un coup de mur 0x990. WHP 0xA8 oriente sa
| vitesse d'après le personnage. Le mur fournit le sens dans $605A.
| L'état 0xB8 en l'air lit déjà ce champ. Conserver la vitesse WHP.
B2_MOTION:
        cmpi.w  #0x990,0x6050(%a5)
        bne.s   .Lmotion
        cmpi.b  #1,0x60dc(%a5)         | première phase avec recul de l'état 0xA8
        bne.s   .Lmotion
        btst    #7,0x605a(%a5)
        beq.s   .Lmotion
        move.l  %d0,-(%sp)
        move.w  0x60da(%a5),%d0
        sub.w   0x64(%a5),%d0
        cmpi.w  #0xa8,%d0
        bne.s   .Lrestore_motion
        btst    #0,0x605a(%a5)
        beq.s   .Lmotion_left
        tst.w   0xe(%a5)
        bpl.s   .Lrestore_motion
        bra.s   .Lreverse_motion
.Lmotion_left:
        tst.w   0xe(%a5)
        ble.s   .Lrestore_motion
.Lreverse_motion:
        neg.w   0xe(%a5)
.Lrestore_motion:
        move.l  (%sp)+,%d0
.Lmotion:
        cmpi.b  #0x15,0x3005(%a6)     | décor aquatique : WH2 0x12 et 0x1D
        bne.s   .Lmove_player
        tst.b   0x4120(%a6)
        beq.s   dm_glide
.Lmove_player:
        jmp     0x16078

| Recadrage contre le mur (WHP 0x4D136, site P1 : trap #15 sur 0x4D130 = add.w d0,2(a0) ; rts). Le joueur a5 sorti
| du mur est en étourdissement ($6068 WHP = $605B WH2) : l'autre (a0) est repoussé. WH2 0x3620A remet en plus la
| glisse de a0 ($606C) à sa vitesse demandée ($606A) ; sur le décor aquatique seulement (la glisse n'existe pas ailleurs).
B2_REFR:
        add.w   %d0,2(%a0)
        cmpi.b  #0x15,0x3005(%a6)
        bne.s   9f
        move.l  %d1,-(%sp)
        tst.b   0x6005(%a0)
        bne.s   1f
        move.w  (DM_REQ-0x108000)(%a6),%d1
        move.w  %d1,(DM_GLIDE-0x108000)(%a6)
        bra.s   2f
1:      move.w  (DM_REQ+2-0x108000)(%a6),%d1
        move.w  %d1,(DM_GLIDE+2-0x108000)(%a6)
2:      move.l  (%sp)+,%d1
9:      rts

| Inertie horizontale du stage. La marche WHP 0x09/0x0A correspond à
| WH2 0x05/0x06. Au sol, atteindre la vitesse demandée progressivement.
dm_glide:
        movem.l %d0-%d2/%a0,-(%sp)
        lea     (DM_REQ-0x108000)(%a6),%a0              | WH2 0x2C5F2/0x2C61E : $606A = vitesse à l'entrée (script ou glisse de l'image
        tst.b   0x6005(%a5)             | précédente), notée avant tout autre test, prise comprise
        beq.s   .Lreq_slot
        addq.l  #2,%a0
.Lreq_slot:
        move.w  0xe(%a5),(%a0)
        lea     (DM_GLIDE-0x108000)(%a6),%a0
        tst.b   0x6005(%a5)
        beq.s   .Lglide_slot
        addq.l  #2,%a0
.Lglide_slot:
        tst.b   0x6058(%a5)           | prise : supprimer l'élan de la glisse
        beq.s   .Lglide_speed
        clr.w   (%a0)
        bra.w   .Lglide_end
.Lglide_speed:
        move.w  0xe(%a5),%d0          | vitesse voulue par le script WHP
        beq.s   .Lglide_ground
        move.w  0x60da(%a5),%d1
        sub.w   0x64(%a5),%d1
        cmpi.w  #9,%d1
        beq.s   .Lglide_ground
        cmpi.w  #10,%d1
        beq.s   .Lglide_ground
        move.w  %d0,%d1               | départ d'un mouvement autre que la marche
        cmpi.w  #0x400,%d1
        ble.s   .Lglide_min
        move.w  #0x400,%d1
.Lglide_min:
        cmpi.w  #-0x400,%d1
        bge.s   .Lglide_seed
        move.w  #-0x400,%d1
.Lglide_seed:
        move.w  %d1,(%a0)
.Lglide_ground:
        move.w  (%a5),%d1
        cmp.w   0x4102(%a6),%d1
        bhi.s   .Lglide_end
        move.w  (%a0),%d1
        move.w  %d0,%d2
        beq.s   .Lglide_brake
        bmi.s   .Lglide_negative
        lsr.w   #7,%d2
        add.w   %d2,%d1
        bmi.s   .Lglide_store
        cmp.w   %d1,%d0
        bhi.s   .Lglide_store
        bra.s   .Lglide_target
.Lglide_negative:
        neg.w   %d2
        lsr.w   #7,%d2
        sub.w   %d2,%d1
        bpl.s   .Lglide_store
        cmp.w   %d1,%d0
        bcs.s   .Lglide_store
        bra.s   .Lglide_target
.Lglide_brake:
        tst.w   %d1
        beq.s   .Lglide_end
        bmi.s   .Lglide_brake_negative
        move.w  %d1,%d2
        lsr.w   #5,%d2
        beq.s   .Lglide_target
        sub.w   %d2,%d1
        bra.s   .Lglide_store
.Lglide_brake_negative:
        move.w  %d1,%d2
        neg.w   %d2
        lsr.w   #5,%d2
        beq.s   .Lglide_target
        add.w   %d2,%d1
        bra.s   .Lglide_store
.Lglide_target:
        move.w  %d0,%d1
.Lglide_store:
        move.w  %d1,(%a0)
        move.w  %d1,0xe(%a5)
.Lglide_end:
        movem.l (%sp)+,%d0-%d2/%a0
        bra.w   .Lmove_player

| ===================== Coup de piège (WH2 0x2C692) =====================
| a0 = joueur touché, d0 = n° d'attaque WH2 (0x410-0x413). WHP : n° système 0x980 + sous-n° (tables de la banque remplies
| avec les valeurs WH2 : réaction $6044/$6045, dégâts), dégâts appliqués par WHP 0x4D534 (adversaire crédité, tir à la corde).
trap_hit:
        movem.l %d0-%d7/%a0-%a6,-(%sp)
        andi.w  #0x3f,%d0
        move.w  %d0,%d2
        addi.w  #0x980,%d0
        bset    #6,0x60d6(%a0)
        move.w  %d0,0x6050(%a0)
        add.w   %d2,%d2
        movea.l 0x2000a0,%a1
        movea.l 19*4(%a1),%a1
        move.b  (%a1,%d2.w),0x6044(%a0)
        move.b  1(%a1,%d2.w),0x6045(%a0)
        move.b  #3,0x6046(%a0)
        clr.b   0x60e0(%a0)
        move.b  #0xff,0x60c0(%a0)
        clr.b   0x6028(%a0)
        move.b  #0x0a,(TRAPDMG-0x108000)(%a6)           | WH2 0x34912 : base des quatre attaques
        btst    #7,0x60d6(%a0)
        beq.s   .Ltrap_regular
        bsr.s   trap_damage_tail
        bra.s   .Ltrap_done
.Ltrap_regular:
        jsr     0x4d534
.Ltrap_done:
        clr.b   (TRAPDMG-0x108000)(%a6)
        movem.l (%sp)+,%d0-%d7/%a0-%a6
        rts

| WHP 0x4D60E exclut les n° de piège en présence du bit 7. Rejoindre
| les garde-fous et le K.-O. de WHP avec le cadre attendu par 0x4DA18.
trap_damage_tail:
        move.l  %a3,-(%sp)
        lea     -0x8000(%a6),%a3
        tst.b   0x6005(%a0)
        bne.s   1f
        lea     -0x7f00(%a6),%a3
1:      moveq   #0x0a,%d1
        jmp     0x4d9ae
| WH2 0xC4A0
cnt_run:
        cmpi.b  #0xfd,(CNT-0x108000)(%a6)
        beq.w   cnt_end
        cmpi.b  #0xfe,(CNT-0x108000)(%a6)
        beq.w   getup
        subq.w  #1,(CTIM-0x108000)(%a6)                 | attente : les deux joueurs au sol (WH2 0xC4B4) ou délai écoulé
        bmi.s   2f
        tst.b   0x4140(%a6)
        bne.w   skip
        lea     -0x8000(%a6),%a0        | WH2 attend que les deux joueurs soient au repos (états WH2 < 0x40) ;
        btst    #0,(C48-0x108000)(%a6)                  | WHP : on attend que le joueur à terre soit dans l'état « K.-O. au sol » (0x140)
        bne.s   1f
        lea     -0x7f00(%a6),%a0
1:      moveq   #0,%d0
        move.b  0x6004(%a0),%d0
        subq.w  #1,%d0
        mulu.w  #0x180,%d0
        addi.w  #0x140,%d0
        cmp.w   0x60da(%a0),%d0
        bne.w   skip
2:      move.b  #1,(C46-0x108000)(%a6)                  | WH2 0xC50E : début du compte
        move.b  #0xfe,(CNT-0x108000)(%a6)
        movem.l %d0-%d7/%a0-%a5,-(%sp)
        jsr     0xf8c6                  | = WH2 0x20BA48
        bne.s   3f
        move.b  #8,0x28(%a1)
        move.b  #1,0xa(%a1)
        move.l  #ob_dig,4(%a1)
        jsr     0xf8c6
        bne.s   3f
        move.b  #8,0x28(%a1)
        move.b  #1,0xa(%a1)
        move.l  #ob_zero,4(%a1)
        jsr     0xf8c6
        bne.s   3f
        move.b  #1,0xa(%a1)
        move.l  #ob_bangw,4(%a1)
3:      movem.l (%sp)+,%d0-%d7/%a0-%a5
        bra.w   skip
| compte de 10 atteint : fin du combat -> séquence de K.-O. de WHP, match décidé en un seul round (WH2 : un seul round en DM)
cnt_end:
        clr.b   (CNT-0x108000)(%a6)
        clr.b   0x4120(%a6)
        rts
| WH2 0x2559A : le joueur à terre se relève (pas à la 3e chute)
getup:  lea     -0x8000(%a6),%a0
        lea     -0x7f00(%a6),%a1
        btst    #0,(C48-0x108000)(%a6)
        bne.s   1f
        exg     %a0,%a1
1:      cmpi.b  #3,0x6026(%a0)
        bcc.w   skip
        cmpi.b  #9,(CTIM-0x108000)(%a6)
        bhi.w   skip
        moveq   #0,%d1
        move.b  0x6005(%a0),%d1
        andi.w  #1,%d1
        | Fixed P1 bounded CPU dispatcher; same human path.
        jmp     0x2f390
.Lcpu_getup_slot:
        nop
        nop

| Les décors DM restent visibles pendant CONTINUE ($3004 = 9).
| Les écrans de fin utilisent les ressources de la banque WHP 0 (dont $2F7A40).
| L'appel 0xFF2C précède le dessin de SAVE DATA et GAME OVER.
B2_RESULTS_EXIT:
        pea     0x14664                 | routine native après la restauration du SR
B2_LEAVE_DM:
        move.w  %sr,-(%sp)
        ori.w   #0x0700,%sr
        clr.b   (0x105f02-0x108000)(%a6)
        clr.b   (RASOK-0x108000)(%a6)
        move.w  #2,0x3c000c
        pea     0x91fc                  | restauration du SR en ROM fixe
        jmp     0x91ea                  | retour banque 0 et timer coupé en ROM fixe
| La routine WHP 0xEAE8 accélère la boucle et écrit dans le contrôle du timer
| vidéo. Le raster DM possède ce registre. Sortir de 0xEAE8 sans le modifier.
dm_no_fast_forward:
        clr.b   0x30db(%a6)
        addq.l  #4,%sp                  | retour du TRAP dans la routine WHP
        rts
        | Conserver les adresses de banque du correctif SCB1 v2 déjà publié.
        .org    .Lcpu_getup_slot+0x40
        .global cpu_getup_human
cpu_getup_human:
4:      move.b  0x3401(%a6),%d0         | joueur humain (WH2 0x25608) : chaque nouvelle action compte
        tst.b   %d1
        beq.s   5f
        move.b  0x3405(%a6),%d0
5:      tst.b   %d0
        beq.s   6f
        addq.b  #1,0x6027(%a0)
        bcc.s   6f
        st      0x6027(%a0)
6:      move.b  0x6027(%a0),%d0
        moveq   #0,%d1
        move.b  0x6026(%a0),%d1
        andi.w  #3,%d1
        cmp.b   gutab(%pc,%d1.w),%d0
        bcs.w   skip
        .global cpu_getup_up
cpu_getup_up:
up:     moveq   #0,%d0                  | WH2 0x2564E
        move.b  0x6026(%a0),%d0
        andi.w  #3,%d0
        add.w   %d0,%d0
        move.b  lftab(%pc,%d0.w),0x600c(%a0)
        move.b  lftab+1(%pc,%d0.w),0x600c(%a1)
        st      0x3409(%a6)
        clr.b   0x6027(%a0)
        clr.b   (CNT-0x108000)(%a6)
        clr.b   0x4120(%a6)
        movem.l %d0-%d7/%a0-%a5,-(%sp)
        movea.l %a0,%a5
        moveq   #0,%d0
        move.b  0x6004(%a5),%d0
        subq.w  #1,%d0
        mulu.w  #0x180,%d0
        moveq   #0,%d1
        move.b  (GETUP-0x108000)(%a6),%d1
        bne.s   7f
        move.w  #0xa5,%d1
7:      add.w   %d1,%d0
        moveq   #0,%d1
        jsr     0x15404
        movem.l (%sp)+,%d0-%d7/%a0-%a5
        bra.w   skip
gutab:  .byte   0x00,0x64,0x8c,0xb4     | WH2 0x256B6 : actions nécessaires selon la chute
lftab:  .byte   0x00,0x00,0x3c,0xb2,0x1e,0xd0,0x0f,0xdf    | WH2 0x256BA : vies (à terre, debout) après relevé
| objets du compte (WH2 0xC570, 0xC5E2, 0xC614, 0xC662)
ob_dig: cmpi.b  #0xfe,(CNT-0x108000)(%a6)
        bne.w   ob_free
        moveq   #0,%d0
        move.b  (CTIM-0x108000)(%a6),%d0
        cmpi.b  #10,%d0
        bcs.s   1f
        moveq   #10,%d0
1:      add.w   %d0,%d0
        move.w  digtab(%pc,%d0.w),8(%a5)
        add.w   %d0,%d0
        move.l  digpos(%pc,%d0.w),(%a5)
        rts
digtab: .word   0x5e48,0x5e4c,0x5e50,0x5e54,0x5e58,0x5e5c,0x5e60,0x5e64,0x5e68,0x5e6c,0x5e4c
digpos: .long   0x90009000,0x90009000,0x90009000,0x90009000,0x90009000,0x90009000,0x90009000,0x90009000,0x90009000,0x90009000,0x90008c00
ob_zero:
        cmpi.b  #0xfe,(CNT-0x108000)(%a6)
        bne.s   ob_free
        moveq   #0,%d0
        move.b  (CTIM-0x108000)(%a6),%d0
        subi.b  #10,%d0
        bmi.s   1f
        move.w  #0x5e48,8(%a5)
        move.l  #0x90009400,(%a5)
        rts
1:      clr.l   (%a5)
        rts
ob_free:
        clr.b   0x28(%a5)
        rts
ob_bangw:                               | « BANG! » au-dessus du joueur humain à terre qui peut encore se relever
        lea     -0x8000(%a6),%a0
        cmpi.b  #0xff,0x600c(%a0)
        beq.s   1f
        lea     -0x7f00(%a6),%a0
        cmpi.b  #0xff,0x600c(%a0)
        bne.s   ob_free
1:      moveq   #0,%d1                  | WH2 : $602F (adversaire ordinateur) -> WHP : joueur absent de $3408
        move.b  0x6005(%a0),%d1
        andi.w  #1,%d1
        btst    %d1,0x3408(%a6)
        beq.s   ob_free
        cmpi.b  #3,0x6026(%a0)
        bcc.s   ob_free
        move.l  %a0,0x7c(%a5)
        move.l  #ob_bang,4(%a5)
        move.b  #1,0x28(%a5)
        move.l  #0x40006400,(%a5)
        tst.b   0x6005(%a0)
        beq.s   ob_bang
        move.l  #0x4000b900,(%a5)
ob_bang:
        lea     bangscr(%pc),%a0
        jsr     0x13102
        tst.b   (CNT-0x108000)(%a6)
        bne.s   1f
        clr.b   0x28(%a5)
1:      rts
bangscr: .word  0x57f4,0x0002,0x0000,0x0001,0x0002,0x0001,0x8000
| ---- Section .b2x : seconde zone de code commune (cases de palettes 24+ de la seconde moitié de DMPAL, après fg.s,
| 0x2F8400-0x2F85FF). Ces cases ne sont jamais des palettes affichées en combat DM (voir build_dm.py, XADDR).
        .section .b2x,"ax"
| plages triées [début, fin) des routines de WHP qui écrivent en VRAM (vrbusy, copie en RAM de l'interruption du sol)
| Experimental safe-return classification, opt-in until ring peak is resolved.
rtab:
        .ifdef  RASTER_SAFE_RETURNS
        | F9E0 : les deux RTS (FA06 et FA14) ont restauré le SR ou n'ont pas
        | accédé à VRAM. rsmap.py les classe déjà 1 (prochain accès = adresse).
        | Exclusion dans la table plutôt qu'un test de PC par IRQ lente.
        .long   0xead0,0xfa06
        .long   0xfa08,0xfa14
        .long   0xfa16,0xfb00
        .else
        .long   0xead0,0xfb00           | couche, colonnes du décor, crédits
        .endif
        .long   0x139b0,0x13a40         | chiffres hexadécimaux FIX
        .long   0x45c1c,0x45c4a         | lignes FIX du bandeau
        .long   0x4d7c0,0x4d800         | recopie adresse+donnée (WHP)
        .long   0x208b00,0x20a600       | routines VRAM de la banque haute WHP
        .long   0x230000,0x230030
        .long   0x2f8900,0x2f8de0       | panorama porté dans la banque DM (0x2F8900)
        .long   0xffffffff
| son WH2 (WH2 0xAA26) : table de correspondance WH2 puis préfixe 0x04 (banque WH2 du pilote Z80 étendu)
| Commande de script 0x10 de WH2 (WH2 0xFD54) : son WH2 donné par l'octet bas du paramètre.
| Reliée à la commande libre 0xF8 de WHP pour les scripts de réaction DM repris de WH2 (flamme, éclair).
scr_snd:
        move.w  (%a0)+,%d0
        andi.w  #0xff,%d0
        beq.s   9f
        movem.l %d0-%d7/%a0-%a6,-(%sp)
        bsr.w   snd_wh2
        movem.l (%sp)+,%d0-%d7/%a0-%a6
9:      rts

snd_wh2:
        andi.w  #0xff,%d0
        move.l  %d1,-(%sp)              | WH2 : la file son ignore une demande identique à la précédente dans la même image ;
        move.w  (0x108206-0x108000)(%a6),%d1            | ici chaque son WH2 passe en deux octets (préfixe 0x04) : on retient les deux derniers
        cmp.w   (0x105f74-0x108000)(%a6),%d1            | sons de l'image (ex. FIGHT! : 6 lettres demandent 0xFC + 0xDB à la même image)
        beq.s   0f
        move.w  %d1,(0x105f74-0x108000)(%a6)
        move.w  #0xffff,(0x105f76-0x108000)(%a6)
0:      cmp.b   (0x105f76-0x108000)(%a6),%d0
        beq.s   1f
        cmp.b   (0x105f77-0x108000)(%a6),%d0
        beq.s   1f
        move.b  (0x105f77-0x108000)(%a6),(0x105f76-0x108000)(%a6)
        move.b  %d0,(0x105f77-0x108000)(%a6)
        move.l  (%sp)+,%d1
        bra.s   5f
1:      move.l  (%sp)+,%d1
        rts
5:
        cmpi.b  #0xef,%d0
        beq.s   2f
        cmpi.b  #0xf0,%d0
        bcc.s   2f
        cmpi.b  #1,(0x10fdaf-0x108000)(%a6)
        bne.s   2f
        tst.b   (0x10fd82-0x108000)(%a6)
        beq.s   2f
        tst.b   (0x10fd8b-0x108000)(%a6)
        bne.s   9f
        tst.b   0xd00046
        bne.s   9f
2:      move.b  sndtab(%pc,%d0.w),%d0
        cmpi.b  #4,%d0
        bcs.s   3f
        cmpi.b  #0xef,%d0
        bcc.s   3f
        move.w  %d0,-(%sp)
        moveq   #4,%d0
        jsr     0x9c66
        move.w  (%sp)+,%d0
3:      jmp     0x9c66
9:      rts
sndtab: .incbin "sndtab.bin"
        .even
        .ifndef RASTER_SAFE_RETURNS
        .if     RASTER_COMPRESSED
| SCB1 v2 also handles the compressed column routine in the Jungle bank.
| The table covers 0xC52C-0xC579. Kinds match rsaddr: address set by the
| next instruction, D2 alone, or D2 + 2*(D3-D0) + 0/1/2.
.Lrslow_compressed:
        subi.w  #0xc52c-0xc39a,%d0
        cmpi.l  #0xc57a-0xc52c,%d0
        bcc.w   .Lrslow_skip
        lea     .Lrslow_compressed_offset(%pc),%a0
        bra.w   .Lrslow_classify
.Lrslow_compressed_table:
        .word   0x1123,0x3333,0x3333,0x3333,0x3344
        .word   0x5553,0x0333,0x3344,0x5530,0x3330
        .endif
        .endif
        .section .b2,"ax"

| ===================== Interruption ligne à ligne protégée =====================
| WH2 (0x2093C6, recopiée en RAM) écrit l'adresse VRAM 0x8432 puis le X de la ligne du sol à chaque interruption timer,
| sans pouvoir rétablir l'adresse VRAM de la boucle principale (registre non relisible). Dans WH2 toutes les écritures
| VRAM ont lieu pendant le VBL et le haut de l'image ; dans WHP le moteur de sprites (0xBB5E) écrit pendant l'image
| (jusqu'aux lignes du sol) : une interruption au milieu d'une suite d'écritures envoyait la suite dans SCB4 (X des
| sprites 51+) -> couche du décor mélangée / bandes noires durables, surtout au K.-O. (images plus chargées).
| Ici : si le PC interrompu est dans une routine qui écrit en VRAM, ou si l'interruption tombe dans le VBL de WHP
| (masque non nul : la boucle principale dessous est peut-être au milieu d'une suite), la ligne n'est pas écrite mais le
| pointeur avance : la ligne garde le X de la dernière ligne écrite (mesuré : de 2 à 82 pixels d'écart sur une
| série de lignes sautées) et la première ligne libre suivante reprend la bonne valeur.
| Lignes du VBL : X et Y de départ de la couche à la place de la table (voir 6: ci-dessous).
        .equ    FLOOR_TABLE_END,0x108600+80*2
rinst:  move.w  0x6a8a(%a6),%d1         | adresse VRAM écrite par WH2 0x2092C2 dans le code RAM d'origine
        lea     rirq(%pc),%a0
        lea     0x6a80(%a6),%a1
        moveq   #(rend-rirq)/2-1,%d0
1:      move.w  (%a0)+,(%a1)+
        dbra    %d0,1b
        move.w  %d1,0x6a80+(radr-rirq)(%a6)
        rts
rirq:   move.w  #2,0x3c000c             | acquittement (WH2)
        movem.l %d0/%a0,-(%sp)
        move.w  8(%sp),%d0              | SR interrompu : masque non nul = dans le VBL de WHP, dont la boucle
        andi.w  #0x0700,%d0             | principale (dessous) peut être au milieu d'écritures VRAM
        bne.s   9f
        move.l  10(%sp),%d0             | PC interrompu (cadre : SR, PC)
        bsr.s   vrbusy
        bne.s   7f                      | routine VRAM de WHP en cours : B2_RSLOW si la plage est connue
        cmpi.w  #0xf800,0x3c0006        | compteur de lignes (bits 15-7) : 0x1F0-0x1FF = VBL
        bcc.s   6f
        move.l  %usp,%a0
        cmpa.l  #FLOOR_TABLE_END,%a0   | si le VBL tarde, le timer peut dépasser la dernière ligne
        bcc.s   .Lraster_restore
        .word   0x33fc                  | move.w #adr,0x3c0000
radr:   .word   0x8432
        .long   0x3c0000
        move.w  (%a0)+,0x3c0002
.Lraster_consume:
        move.l  %a0,%usp
.Lraster_restore:
        movem.l (%sp)+,%d0/%a0
        rte
6:      move.w  radr(%pc),%d0           | VBL : X et Y de départ de la couche (B2_POS, a5 = a6+4) à la place de la
        move.w  %d0,0x3c0000            | table : si B2_VBL doit sauter B2_POS, le haut de l'image garde le X de
        move.w  0x108232,0x3c0002       | départ et non celui de la dernière ligne du sol
        subi.w  #0x200,%d0
        move.w  %d0,0x3c0000
        move.w  0x108226,0x3c0002
rskip:
9:      move.l  %usp,%a0               | ligne sautée ou VBL : entrée consommée
        addq.l  #2,%a0
        bra.s   .Lraster_consume
7:      move.l  %usp,%a0
        cmpa.l  #FLOOR_TABLE_END,%a0   | protège aussi les chemins SCB1 et SCB3
        bcc.s   .Lraster_restore
        cmpi.w  #0xec60,0x2f8802        | banque DM en place (1re entrée de tbl) : sinon pas de saut en ROM
        bne.s   9b
        .word   0x4ef9                  | jmp B2_RSLOW (absolu long : taille fixe pour le test de longueur ci-dessous)
        .long   B2_RSLOW
| Z = 0 si d0 (PC) est dans une routine qui écrit en VRAM ; aussi appelé par B2_VBL (copie en RAM)
vrbusy: cmpi.l  #0xead0,%d0
        bcc.s   2f
        cmpi.l  #0xeac6,%d0             | boucle d'attente du VBL de WHP (0xEACA) : cas courant
        bcc.s   5f
        cmpi.l  #0x9900,%d0             | 0x9900-0xEAC5 : texte FIX, moteurs de sprites 0xA4xx et 0xBB5E
        bcc.s   8f
5:      moveq   #0,%d0
        rts
2:      .word   0x41f9                  | lea rtab,a0 (absolu long) : plages triées [début, fin) des routines qui
        .long   rtab                    | écrivent en VRAM (ROM, .b2x)
3:      cmp.l   (%a0)+,%d0
        bcs.s   5b
        cmp.l   (%a0)+,%d0
        bcc.s   3b
8:      moveq   #1,%d0
        rts
rend:
        .if     (rend-rirq) > 0xc0              | copie en RAM 0x10EA80-0x10EB3F ; 0x10EB40 : relais de premier plan (fg.s)
        .error  "interruption ligne à ligne trop longue pour la RAM"
        .endif
| B2_RSLOW (28/11) : interruption du sol tombée dans le moteur de sprites de WHP 0xBBA2-0xBC0F (cas le plus fréquent
| de ligne sautée). D'après rsmap.py (vérifié par rsck.lua) : 0xBBA2-0xBBFB = genre 1, l'accès VRAM suivant de WHP pose
| l'adresse -> la ligne est écrite, rien à remettre ; 0xBBFC-0xBC0F = effacement SCB3 0xBBF8, genres 6/7 -> ligne écrite
| puis adresse 0x8200 + d3/2 (+1 en 0xBC06-0xBC0B) remise ; d3 est celui de la routine (l'interruption n'y touche pas).
| Les colonnes SCB1 0xC39A-0xC477 passent par la carte rsaddr après le chemin rapide SCB3.
| Entrée par jmp depuis la copie RAM : pile = d0, a0 sauvés, SR, PC.
B2_RSLOW:
        move.l  10(%sp),%d0             | PC interrompu
        subi.l  #0xbba2,%d0
        cmpi.l  #0xbc10-0xbba2,%d0
        bcc.s   9f
        cmpi.w  #0xf800,0x3c0006        | lignes du VBL : inchangé
        bcc.s   9f
        move.w  0x6a80+(radr-rirq)(%a6),0x3c0000   | ligne du sol (comme rirq)
        move.l  %usp,%a0
B2_RSLOW_WRITE:
        move.w  (%a0)+,0x3c0002
        move.l  %a0,%usp
        subi.w  #0xbbfc-0xbba2,%d0
        bcs.s   8f                      | genre 1 : rien à remettre
        subi.w  #0xbc06-0xbbfc,%d0
        cmpi.w  #0xbc0c-0xbc06,%d0
        scs     %d0                     | genre 7 : +1
        andi.w  #1,%d0
        add.w   %d0,%d0
        add.w   %d3,%d0
        lsr.w   #1,%d0                  | d3/2 + 0 ou 1 (d3 pair)
        addi.w  #0x8200,%d0
        move.w  %d0,0x3c0000            | adresse de WHP remise
8:      movem.l (%sp)+,%d0/%a0
        rte
9:
        .ifdef  RASTER_SAFE_RETURNS
        jmp     0x10ea80+(rskip-rirq)   | conserver le chemin du build expérimental historique
        .else
        jmp     .Lrslow_scb1:l
        .endif
| Le registre d'adresse VRAM n'est pas relisible. Quand le VBL de WHP tombe au milieu d'une routine de la boucle
| principale qui écrit en VRAM, B2_VBL ne peut écrire la position de départ de la couche (B2_POS) que s'il sait remettre
| ensuite l'adresse de la routine : rsaddr la déduit des registres sauvés pour les routines de WHP les plus souvent
| interrompues. (Même calcul possible pour chaque ligne du sol, mais trop lent : une interruption par ligne de 768
| cycles ; essayé le 27/11, le VBL n'arrivait plus à passer.)
| rsaddr : adresse VRAM courante d'une routine de WHP interrompue, d'après ses registres (tools/build/dm/rsmap.py).
| Entrée : d0.l = PC (< 0x10000, mot haut nul), d1.w = d0, d2/d3 de la routine. Sortie d0.l : -1 inconnu, -2 sûr (l'accès VRAM
| suivant de la routine pose l'adresse), sinon l'adresse à remettre. Détruit d1, a0.
rsaddr: swap    %d1
        move.w  %d0,%d1                 | d1 = PC : d0 de la routine
        swap    %d1
        lea     rsreg(%pc),%a0          | régions : début, longueur, carte (relative)
1:      sub.w   (%a0)+,%d0
        bcs.s   2f
        cmp.w   (%a0)+,%d0
        bcs.s   4f
        bra.s   3f
2:      addq.l  #2,%a0
3:      addq.l  #2,%a0
        swap    %d1
        move.w  %d1,%d0
        swap    %d1
        tst.w   (%a0)
        bne.s   1b
9:      moveq   #-1,%d0
        rts
4:
.Lrsdecode:
        adda.w  (%a0),%a0               | carte : un quartet par mot ; retenue = quartet bas
        lsr.w   #2,%d0
        bcs.s   5f
        move.b  0(%a0,%d0.w),%d0
        lsr.b   #4,%d0
        bra.s   6f
5:      move.b  0(%a0,%d0.w),%d0
        andi.b  #15,%d0
6:      subq.w  #3,%d0
        bcc.s   7f
        addq.w  #2,%d0
        bmi.s   9b                      | 0 : inconnu
        bne.s   8f
        moveq   #-2,%d0                 | 1 : sûr
        rts
8:      move.w  %d2,%d0                 | 2 : adresse de départ (d0 pas encore chargé) ; mot haut de d0 nul
        rts
7:      subq.w  #3,%d0
        bcc.s   10f
        addq.w  #3,%d0                  | 3, 4, 5 : colonne SCB1 : d2 + 2*(d3 - d0) + 0, 1, 2
        add.w   %d3,%d0
        sub.w   %d1,%d0
        add.w   %d3,%d0
        sub.w   %d1,%d0
        add.w   %d2,%d0
        rts
10:     move.w  %d3,%d1                 | 6, 7 : effacement SCB3 0xBBF8 : 0x8200 + d3/2 + 0, 1
        lsr.w   #1,%d1
        add.w   %d1,%d0
        addi.w  #0x8200,%d0
        rts
        .include "rsmap.inc"            | régions
        .include "rsmapd.inc"           | cartes (quartets)
        .even

        .ifndef RASTER_SAFE_RETURNS
| SCB1 v2 : chemin déjà utilisé par le kit IPS. D0 = PC interrompu - 0xBBA2.
.Lrslow_scb1:
        subi.l  #0xc39a-0xbba2,%d0
        cmpi.l  #0xc47a-0xc39a,%d0
        bcc.s   .Lrslow_return
        .if     RASTER_COMPRESSED
        lea     rsoffc39a(%pc),%a0
.Lrslow_classify:
        .endif
        move.l  %d1,-(%sp)
        move.w  6(%sp),%d1              | D0 de la boucle, avant les sauvegardes D1, D0 et A0
        .if     RASTER_COMPRESSED == 0
        lea     rsoffc39a(%pc),%a0
        .endif
        bsr.w   .Lrsdecode
        move.l  (%sp)+,%d1
        cmpi.l  #-1,%d0
        beq.s   .Lrslow_skip
.Lrslow_apply:
        cmpi.w  #0xf800,0x3c0006        | aucune restauration pendant le VBL
        bcc.s   .Lrslow_skip
        move.w  0x6a80+(radr-rirq)(%a6),0x3c0000
        move.l  %usp,%a0
        move.w  (%a0)+,0x3c0002
        move.l  %a0,%usp
        tst.l   %d0
        bmi.s   1f                      | -2 : la prochaine écriture pose une adresse
        move.w  %d0,0x3c0000
1:      movem.l (%sp)+,%d0/%a0
        rte
.Lrslow_return:
        bmi.s   .Lrslow_ram_sort        | comparaison précédente négative : PC inférieur à 0xC39A
        cmpi.l  #0xfa14-0xc39a,%d0
        beq.s   1f
        .if     RASTER_COMPRESSED
        bra.w   .Lrslow_compressed
        .endif
.Lrslow_skip:
        jmp     0x10ea80+(rskip-rirq)
.Lrslow_ram_sort:
        subi.w  #0x99de-0xc39a,%d0
        cmpi.w  #0x9a68-0x99de,%d0      | tri des listes de sprites en RAM, avant la pose de l'adresse VRAM
        bcc.s   .Lrslow_skip
1:      moveq   #-2,%d0
        bra.s   .Lrslow_apply
        .if     RASTER_COMPRESSED
.Lrslow_compressed_offset:
        .word   .Lrslow_compressed_table-.
        .endif
        .endif

        .if     SHARED_FIRE
        .section .fire_lookup,"ax"
| A2 pointe sur les deux bornes et les deux pointeurs de boîte.
        cmp.w   (%a2)+,%d7
        bcs.s   1f
        cmp.w   (%a2)+,%d7
        bhi.s   2f
        movea.l (%a2),%a2
        rts
1:      addq.l  #2,%a2
2:      movea.l 4(%a2),%a2
        rts
        .endif
