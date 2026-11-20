| Répartiteur TRAP #15 (vecteur 0xBC) et petits relais, dans les blocs debug morts de WHP.
| Site d'appel : trap #15 ; .long cible_WHP   (6 octets, remplace jsr cible.l)
| Combat DM en cours (DMACT, posé par le crochet de stage avec la banque) et cible présente dans la
| table de la banque DM (paires cible_WHP, routine_banque ; fin = 0,0) -> routine de la banque ; sinon cible WHP.
        .equ    DMACT,0x105f02
        .equ    TBL,0x2f8800
        .section .sa,"ax"
trap15: move.l  %a0,-(%sp)
        move.l  %d0,-(%sp)
        movea.l 10(%sp),%a0             | a0 = site + 2
        move.l  (%a0)+,%d0              | d0 = cible WHP, a0 = retour (site + 6)
        move.l  %a0,10(%sp)
        tst.b   DMACT
        beq.s   2f
        lea     TBL,%a0
1:      cmp.l   (%a0)+,%d0
        beq.s   3f
        tst.l   (%a0)+
        bne.s   1b
        bra.s   2f
3:      move.l  (%a0),%d0
2:      movea.l 4(%sp),%a0
        move.w  8(%sp),4(%sp)           | cadre RTE : SR, cible, puis adresse de retour
        move.l  %d0,6(%sp)
        move.l  (%sp)+,%d0
        rte
        .section .sb,"ax"
| relais pour les sites qui n'étaient pas des jsr : instructions WHP d'origine
th_ttl: trap    #15                     | état initial de l'objet titre de stage (0x1D334)
        .long   0x1d33e
        rts
th_life: move.b #0xc0,0x600c(%a1)       | vies de départ (0x103B2)
        move.b  #0xc0,0x600d(%a1)
        rts
th_tick: moveq  #1,%d0                  | décompte de la minuterie (0x11764) ; Z = temps écoulé
        move.b  0x4109(%a6),%d1
        andi.b  #0xef,%ccr
        sbcd    %d0,%d1
        move.b  %d1,0x4109(%a6)
        move.b  0x30c5(%a6),0x3009(%a6)
        jsr     0x117c2
        tst.b   0x4109(%a6)
        rts
        .section .sc,"ax"
th_dmg: move.b  %d1,0x6a08(%a3)         | application des dégâts (0x4D9C2) ; retenue = victime K.-O.
        sub.b   %d1,0x600c(%a0)
        bcs.s   1f
        cmpi.b  #0x61,0x600c(%a0)
        bcc.s   2f
        st.b    0x607d(%a0)
2:      andi.b  #0xfe,%ccr
1:      rts
th_tinit: move.b 0x3414(%a6),0x4109(%a6) | minuterie de départ (0x10148)
        rts
th_bars: jsr    0x454c8                 | barres de vie WHP puis suite de l'affichage (0x45472)
        jmp     0x45668
th_bon: clr.b   0x3056(%a6)             | bonus de fin de round (site 0x11E3A, TRAP #15) ; en DM : bonus de WH2
        jmp     0x12ada
| interruption timer (vecteur 0x68 -> 0x901E) : en combat DM, routine ligne à ligne de WH2 copiée en RAM (0x10EA00)
        .section .sd,"ax"
tirq:   tst.b   0x105f02
        beq.s   1f
        jmp     0x10ea80                | code WH2 recopié en RAM (0x10EA00 dans WH2 ; déplacé : $6A06 est une variable WHP)
1:      move.w  #2,0x3c000c
        rte
th_cin: tst.b   0x4120(%a6)             | entrée de l'ordinateur coupée pendant $4120 (site 0x3A822, TRAP #15) ;
        rts                             | en DM : laissée passer pendant les déplacements imposés de WH2 (C46 = 1 ou 2)
