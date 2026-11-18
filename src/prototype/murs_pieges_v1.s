| WHP deathmatch prototype : murs piégés (rebond + dégâts) en VS 2 joueurs
| Code placé dans des blocs de debug morts (gardés par tst.b $30cd(a6), toggle neutralisé)
        .equ DMG, 16
        .equ FORCE, 0x105e80          | octet RAM libre : !=0 force le mode (tests)
        .equ SND_PLAY, 0x9c66
        .equ RTS_STUB, 0x4cbd0

        .section .c1,"ax"             | 0x4d564, 60 octets
wall_p1:
        add.w   %d0,2(%a5)
        bsr.w   trap
        lea     -0x7f00(%a6),%a0
        rts
wall_p2:
        add.w   %d0,2(%a5)
        bsr.w   trap
        lea     -0x8000(%a6),%a0
        rts
trap:
        tst.b   FORCE
        bne.s   1f
        cmpi.w  #0x0101,0x10fdb6       | P1 et P2 humains
        beq.s   1f
        rts
1:      movem.l %d0-%d2,-(%sp)
        jmp     trap2

        .section .c2,"ax"             | 0x4d5d2, 60 octets
trap2:
        move.w  0xe(%a5),%d1          | vx
        move.w  %d0,%d2
        eor.w   %d1,%d2
        bpl.s   out                   | pas vers le mur
        tst.w   0x12(%a5)             | ax != 0 : recul de coup (decelere)
        beq.s   out
        move.w  %d1,%d2
        bpl.s   1f
        neg.w   %d2
1:      cmpi.w  #0x100,%d2
        bcs.s   out
        neg.w   0xe(%a5)              | rebond
        neg.w   0x12(%a5)
        move.b  0x600c(%a5),%d2
        cmpi.b  #0xff,%d2
        beq.s   out
        jmp     trap3
out:    movem.l (%sp)+,%d0-%d2
        rts

        .section .c3,"ax"             | 0x4d6de, 58 octets
trap3:
        cmpi.b  #DMG,%d2
        bls.s   1f
        subi.b  #DMG,%d2
        bra.s   2f
1:      moveq   #1,%d2
2:      move.b  %d2,0x600c(%a5)
        cmpi.b  #0x61,%d2
        bcc.s   3f
        st      0x607d(%a5)
3:      moveq   #0x2b,%d0
        jsr     SND_PLAY
        jmp     out
