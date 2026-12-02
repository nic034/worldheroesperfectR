| Sons WH2 : toute demande de son du moteur WH2 (0x200A52) passe ici.
| Commandes 0x04-0xEE -> préfixe 0x04 (banque WH2 du pilote Z80 étendu) + n° WH2, dans la file son de WHP (0x9C66).
        .section .s,"ax"
t_snd:  cmpi.b  #4,%d0
        bcs.s   1f
        cmpi.b  #0xef,%d0
        bcc.s   1f
        move.w  %d0,-(%sp)
        moveq   #4,%d0
        jsr     0x9c66
        move.w  (%sp)+,%d0
1:      jmp     0x9c66

| Le bloc remplace les 50 octets de navigation de chaque joueur.
| Droite reste prioritaire si les deux directions sont pressées.
        .section .ms_cursor,"ax"
        .macro  cursor input
        move.b  \input,%d0
        andi.b  #0x0c,%d0
        beq.s   1f
        lsr.b   #3,%d0
        andi.w  #1,%d0
        cmp.w   0x40(%a5),%d0
        beq.s   1f
        move.w  %d0,0x40(%a5)
        move.w  #0xee,%d0
        jsr     0x252a26
        .rept 6
        nop
        .endr
1:
        .endm
        cursor  0x10fd96
        cursor  0x10fd9c
