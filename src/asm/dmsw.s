| Aiguillages en ROM fixe (blocs debug morts). Stage DM = $3005 dans [0x15,0x1C].
| Appel : jsr dm_sw ; dc.l cible_WHP, cible_banque_DM
        .equ    STG,0x10b005
        .section .sa,"ax"
dm_sw:  move.l  %a0,-(%sp)
        movea.l 4(%sp),%a0
        cmpi.b  #0x15,STG
        bcs.s   1f
        cmpi.b  #0x1d,STG
        bcc.s   1f
        addq.l  #4,%a0
1:      move.l  (%a0),4(%sp)
        movea.l (%sp)+,%a0
        rts
sw_ttl: jsr     dm_sw
        .long   0x1d33e, B2_TITLE
        .section .sb,"ax"
sw_v1:  jsr     dm_sw
        .long   0xec60, B2_V1
sw_v2:  jsr     dm_sw
        .long   0xebe8, B2_V2
sw_h1:  jsr     dm_sw
        .long   0xf334, B2_H1
sw_h2:  jsr     dm_sw
        .long   0xef9c, B2_H2
        .section .sc,"ax"
sw_pos: jsr     dm_sw
        .long   0xf3ec, B2_POS
sw_obj: jsr     dm_sw
        .long   0x17c0a, B2_OBJ
sw_ini: jsr     0x1711e
        jsr     dm_sw
        .long   9f, B2_INIT
9:      rts
