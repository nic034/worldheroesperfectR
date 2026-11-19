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
