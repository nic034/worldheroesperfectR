        .equ OFF_3408, 570
        .equ OFF_3006, 520
        .equ OFF_422C, 638
        .equ SAVEBUF, 0x105000
        .equ DMFLAG,  0x105f00          | résultat : 0 = NORMAL GAME, 1 = DEATH MATCH (copie de $4131 WH2)
        .equ DMSEL,   0x105f01          | choix par joueur (copie de $4555 WH2)
        .section .e,"ax"
| ---- entrée : WHP -> état WH2 au saut vers 0x4220A ----
ms_enter:
        movem.l %d0-%d7/%a0-%a6,-(%sp)
        lea     env_ranges,%a0          | 1) sauvegarde des zones WHP
        lea     SAVEBUF,%a2
1:      move.l  (%a0)+,%d0
        beq.s   3f
        movea.l %d0,%a1
        move.w  (%a0)+,%d1
2:      move.w  (%a1)+,(%a2)+
        dbra    %d1,2b
        bra.s   1b
3:      lea     env_ranges,%a0          | 2) chargement de l'état WH2
        lea     env_data,%a2
4:      move.l  (%a0)+,%d0
        beq.s   6f
        movea.l %d0,%a1
        move.w  (%a0)+,%d1
5:      move.w  (%a2)+,(%a1)+
        dbra    %d1,5b
        bra.s   4b
6:      lea     env_slots,%a0           | 3) objets actifs de WH2 (fond, etc.)
        lea     0x100000,%a1
        move.w  #(0x3100/2-1),%d1
7:      move.w  (%a0)+,(%a1)+
        dbra    %d1,7b
        | état de partie vivant = celui de WHP (joueurs en jeu, langue), choix précédent = DMFLAG
        lea     SAVEBUF,%a2
        move.w  OFF_3408(%a2),0x10b408
        move.w  OFF_3006(%a2),0x10b006
        move.w  OFF_422C(%a2),0x10c22c  | minuterie : celle de WHP (WH2 la réarme à 0x2C0 si < 0x140)
        move.b  DMFLAG,0x10c131
        move.b  %d0,0x3a000f            | 4) banque de palettes 1 + palettes WH2
        lea     ms_pal,%a0
        lea     0x400000,%a1
        move.w  #0x0fff,%d1
8:      move.w  (%a0)+,(%a1)+
        dbra    %d1,8b
        lea     env_vram,%a0           | 5) VRAM sprites de WH2 (fond déjà dessiné, restes WHP effacés)
        lea     0x3c0000,%a1
        move.w  #1,4(%a1)              | modulo VRAM = 1
9:      move.w  (%a0)+,%d0
        cmpi.w  #0xffff,%d0
        beq.s   10f
        move.w  %d0,(%a1)              | adresse VRAM
        move.w  (%a0)+,%d1
11:     move.w  (%a0)+,2(%a1)
        dbra    %d1,11b
        bra.s   9b
10:     movem.l (%sp)+,%d0-%d7/%a0-%a6
        rts
| ---- sortie : résultat + retour à l'état WHP ----
ms_exit:
        movem.l %d0-%d7/%a0-%a6,-(%sp)
        move.w  0x108206,-(%sp)         | compteur d'images de WH2 (dépend du temps passé par le joueur dans le sélecteur)
        move.b  0x10c131,DMFLAG
        move.b  0x10c555,DMSEL
        move.w  0x10b408,-(%sp)         | joueurs en jeu : valeur vivante (un joueur a pu rejoindre)
        lea     env_ranges,%a0
        lea     SAVEBUF,%a2
1:      move.l  (%a0)+,%d0
        beq.s   3f
        movea.l %d0,%a1
        move.w  (%a0)+,%d1
2:      move.w  (%a2)+,(%a1)+
        dbra    %d1,2b
        bra.s   1b
3:      move.w  (%sp)+,0x10b408
        move.w  (%sp)+,0x10eb60         | -> graine des variantes de décor (B2_LAYI) : WHP remet son compteur à zéro
                                        | après le dernier choix du joueur, la variante de ciel ne changeait jamais
        lea     0x100028,%a1            | désactive tous les objets (écran suivant propre)
        move.w  #(0x3100/0x80-1),%d1
4:      clr.b   (%a1)
        lea     0x80(%a1),%a1
        dbra    %d1,4b
        movem.l (%sp)+,%d0-%d7/%a0-%a6
        rts
        .balign 2
| MODE SELECT's MVS captions use palette 15 (see build_ms.py). Palette 0
| still supplies the black edge mask through colour 2.
ms_pal: .incbin "wh2_ms_pal.bin",0,0x1e0
        .word   0x8000,0x8000,0x00d0,0x8000,0x00d0,0x8000,0x8000,0x8000
        .word   0x8000,0x8000,0x7fff,0x8000,0x7fff,0x8000,0x8000,0x8000
        .incbin "wh2_ms_pal.bin",0x200,0x1e00
        .include "env_tables.s"
        .balign 2
env_vram: .incbin "env_vram.bin"
        .balign 2
ms_run:
        jsr     ms_enter
        jsr     0x24220a
        jmp     ms_exit
