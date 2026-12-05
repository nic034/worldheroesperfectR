| crochet du chargement de stage WHP (0x1711E : jsr 0x16B6A ; 0x16B6A recharge d0 lui-même)
| Le sélecteur commun réside à la même adresse dans toutes les banques DM.
        .equ    DMFLAG,0x105f00-0x108000
        .equ    BANKREG,0x2ffff0
        .equ    DMACT,0x105f02-0x108000
        .section .c7,"ax"
        bra.s   .Lc7_end               | saut vers la suite WHP à 0x4d60e
        .global st_hook
st_hook:
        move.w  %sr,-(%sp)
        ori.w   #0x0700,%sr
        moveq   #0,%d0
        tst.b   DMFLAG(%a6)
        beq.s   9f
        cmpi.l  #FIGHTRET,6(%sp)      | adresse du parent, après empilement du SR
        bne.s   9f
        tst.b   DMACT(%a6)
        bne.s   8f
        move.w  #2,BANKREG             | amorçage depuis WHP seulement
8:      jsr     B2_STAGE               | choisit le stage ($3005), rend la banque dans d0
9:      move.w  %d0,BANKREG
        move.b  %d0,DMACT(%a6)
        move.w  (%sp)+,%sr            | rendre les IRQ après publication de la banque et de DMACT
        jmp     0x16b6a
        .org    0x42
.Lc7_end:
