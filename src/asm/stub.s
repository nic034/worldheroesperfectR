        .equ BANKREG, 0x2ffff0
        .section .c4,"ax"            | 0x4d76c (bloc debug mort, 58 octets)
ms_hook:
1:      jsr     0x1d678              | PLAYER SELECT d'origine (WHP)
        move.b  0x10b408,-(%sp)      | joueurs en jeu avant le MODE SELECT
        move.w  #1,BANKREG           | banque 1 = moteur WH2 + MODE SELECT
        jsr     MS_ENTER             | état WH2 d'entrée (palettes, objets, couches)
        jsr     0x24220a             | MODE SELECT de WH2 (relogé)
        jsr     MS_EXIT              | résultat + état WHP rétabli
        move.w  #0,BANKREG           | retour banque 0 (données WHP)
        move.b  (%sp)+,%d0
        cmp.b   0x10b408,%d0         | un joueur a rejoint pendant l'écran :
        bne.s   1b                   | retour au PLAYER SELECT, comme WH2 (0x188C8)
        rts
