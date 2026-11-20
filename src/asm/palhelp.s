| Palettes : index >= 0x400 (d.w négatif après <<5) -> table DMPAL de la banque DM
| a = 0x1000 + d.w (signe étendu) ; si d.w < 0 : a += DMPAL + 0x7000  => DMPAL + (d.w - 0x8000)
        .equ    K,DMPAL+0x7000
        .section .p1,"ax"
h_a1d1: lea     0x1000.w,%a1
        adda.w  %d1,%a1
        tst.w   %d1
        bpl.s   1f
        adda.l  #K,%a1
1:      rts
h_a0d0: lea     0x1000.w,%a0
        adda.w  %d0,%a0
        tst.w   %d0
        bpl.s   1f
        adda.l  #K,%a0
1:      rts
h_a1d0: lea     0x1000.w,%a1
        adda.w  %d0,%a1
        tst.w   %d0
        bpl.s   1f
        adda.l  #K,%a1
1:      rts
        .section .p2,"ax"
h_d7ba: lea     0x400000,%a1
h_a0d0b: lea    0x1000.w,%a0
        adda.w  %d0,%a0
        tst.w   %d0
        bpl.s   1f
        adda.l  #K,%a0
1:      rts
h_a2d1: lea     0x1000.w,%a2
        adda.w  %d1,%a2
        tst.w   %d1
        bpl.s   1f
        adda.l  #K,%a2
1:      rts
| « ROUND n » puis « FIGHT » de WHP (site 0x1D1BC, TRAP #15) : en DM, remplacé par l'intro DEATH MATCH de WH2 (B2_INTRO)
h_rf:   jsr     0x1d3b6.l
        jmp     0x1d4ea.l
