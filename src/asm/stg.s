| crochet du chargement de stage WHP (0x1711E : jsr 0x16B6A ; 0x16B6A recharge d0 lui-même)
| combat d'une partie DEATH MATCH -> banque DM du stage (2 + (id-0x15)/2) ; tout autre appel -> banque 0
        .equ    DMFLAG,0x105f00
        .equ    BANKREG,0x2ffff0
        .equ    STG,0x10b005
        .equ    DMACT,0x105f02
        .section .c7,"ax"
st_hook:
        moveq   #0,%d0
        tst.b   DMFLAG
        beq.s   9f
        cmpi.l  #FIGHTRET,4(%sp)
        bne.s   9f
        move.w  #2,BANKREG              | B2_STAGE est à la même adresse dans toutes les banques DM
        jsr     B2_STAGE                | choisit le stage ($3005), rend la banque dans d0
9:      move.w  %d0,BANKREG
        move.b  %d0,DMACT               | combat DM en cours (répartiteur TRAP #15)
        jmp     0x16b6a
