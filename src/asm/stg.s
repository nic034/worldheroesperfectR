| crochet du chargement de stage WHP (0x1711E : jsr 0x16B6A)
| combat d'une partie DEATH MATCH -> banque DM ; tout autre appel -> banque 0
        .equ    DMFLAG,0x105f00
        .equ    BANKREG,0x2ffff0
        .section .c7,"ax"
st_hook:
        tst.b   DMFLAG
        beq.s   1f
        cmpi.l  #FIGHTRET,4(%sp)
        bne.s   1f
        move.b  #0x15,0x10b005          | essai : tout combat DM sur le stage DM 0x15 (Skinhead)
        move.w  #2,BANKREG
        jmp     0x16b6a
1:      move.w  #0,BANKREG
        jmp     0x16b6a
