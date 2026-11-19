| crochet du chargement de stage WHP (0x1711E : jsr 0x16B6A)
| combat d'une partie DEATH MATCH -> banque DM ; tout autre appel -> banque 0
        .equ    DMFLAG,0x105f00
        .equ    BANKREG,0x2ffff0
        .section .c7,"ax"
st_hook:
        tst.b   DMFLAG
        beq.s   1f
        cmpi.l  #0x10028,4(%sp)
        bne.s   1f
        move.w  #2,BANKREG
        jmp     0x16b6a
1:      move.w  #0,BANKREG
        jmp     0x16b6a
