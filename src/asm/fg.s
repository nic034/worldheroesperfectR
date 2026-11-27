| Objets de WH2 dessinés par le moteur de sprites de WHP : position appliquée pendant le VBL.
| Le moteur de WHP déplace ses objets pendant l'image (lignes 112-234), WH2 pendant le VBL : un objet traversé par le
| faisceau au moment de l'écriture s'affichait coupé (haut à l'ancienne position, bas à la nouvelle). Touchés : piliers
| de l'entrepôt (WH2 0x12) et chaînes de l'usine (WH2 0x13), 17 tuiles de haut, second pool (300+) ; objets des pièges
| de WH2 0x15, 0x17 et 0x1A, premier pool (82+), coupés à presque chaque image.
| Correction : chaque objet alloué par le code de stage de WH2 reçoit une colonne de plus devant lui (le « relais » :
| 1 pixel de large, tuile vide 0x10). Sa première colonne est chaînée au relais ; le matériel ignore alors la position
| qu'y écrit le moteur et prend celle du relais, que le VBL recopie depuis la première colonne (Y, hauteur, X - 1).
| Code indépendant de sa position, rangé dans les cases de palettes 24+ de la seconde moitié de DMPAL (0x2F8300 ;
| chargées comme palettes 0xD8-0xEF, inutilisées en DM) ; appelé à la place des allocateurs de WHP (WH2 0x20B4A2 ->
| 0xF69C, WH2 0x20B3CA -> 0xF5C4) et par B2_VBL.
| Limite connue : la libération de WHP (0xF73A) ne rend pas la colonne du relais, et FGN n'est remis à zéro qu'au
| chargement du stage (B2_INIT). Un objet relayé libéré puis réalloué en combat perdrait donc une colonne par cycle,
| jusqu'à FGMAX relais ; au-delà, objets alloués sans relais. Mesuré le 27/11 sur 5 000-7 000 images par stage : les
| objets de WH2 sont alloués une seule fois, au chargement (FGN = 2 au plus, premier pool au plus 93 < 100).
        .equ    FGN,0x10eb40            | nombre de relais (mot, remis à zéro par B2_INIT), puis leurs emplacements (mots)
        .equ    FGMAX,8
        .section .fg,"ax"
        bra.s   allocb                  | +0 : second pool
        bra.w   vbl                     | +2 : VBL
        move.l  %a1,-(%sp)              | +6 : premier pool
        lea     0xf5c4,%a1
        bra.s   alloc
allocb: move.l  %a1,-(%sp)
        lea     0xf69c,%a1
| Entrée : d0 = nombre de colonnes, a5 = objet. Sortie comme l'allocateur : Z = 1 et d0 = 0 si réussi (d0 = -1 sinon).
alloc:  cmpi.w  #FGMAX,FGN
        bcc.s   9f                      | table pleine : allocation normale
        move.w  %d0,-(%sp)
        addq.w  #1,%d0
        jsr     (%a1)
        bne.s   8f
        move.w  (%sp)+,%d0
        move.b  %d0,0x1e(%a5)           | la libération rend les colonnes de l'objet, pas le relais
        move.w  0x1c(%a5),%d1           | relais
        addq.w  #1,0x1c(%a5)            | l'objet commence après
        lea     FGN,%a1
        move.w  (%a1),%d0
        addq.w  #1,(%a1)+
        add.w   %d0,%d0
        move.w  %d1,0(%a1,%d0.w)
        move.w  %sr,-(%sp)
        ori.w   #0x0700,%sr             | pas d'interruption au milieu d'une écriture VRAM
        lea     0x3c0000,%a1
        move.w  #1,4(%a1)
        move.w  %d1,%d0
        ori.w   #0x8000,%d0
        move.w  %d0,(%a1)
        move.w  #0x00ff,2(%a1)          | SCB2 : 1 pixel de large, pleine hauteur
        addi.w  #0x200,%d0
        move.w  %d0,(%a1)
        clr.w   2(%a1)                  | SCB3 : hauteur nulle jusqu'au premier VBL
        lsl.w   #6,%d1
        move.w  %d1,(%a1)
        moveq   #31,%d1
1:      move.w  #0x10,2(%a1)            | SCB1 : tuile vide 0x10, palette 0
        clr.w   2(%a1)
        dbf     %d1,1b
        move.w  (%sp)+,%sr
        moveq   #0,%d0
        move.l  (%sp)+,%a1
        rts
8:      addq.l  #2,%sp
        moveq   #-1,%d0
        move.l  (%sp)+,%a1
        rts
9:      move.l  %a1,-(%sp)              | allocateur de WHP appelé tel quel, a1 rendu intact
        move.l  4(%sp),%a1
        move.l  (%sp)+,(%sp)
        rts
| Appelé dans le VBL (interruptions masquées, boucle principale hors écriture VRAM).
vbl:    lea     FGN,%a0
        move.w  (%a0)+,%d2
        beq.s   9f
        subq.w  #1,%d2
        lea     0x3c0000,%a1
1:      move.w  (%a0)+,%d4
        addi.w  #0x8201,%d4             | SCB3 de la première colonne
        move.w  %d4,(%a1)
        nop
        move.w  2(%a1),%d0
        addi.w  #0x200,%d4              | SCB4 de la première colonne
        move.w  %d4,(%a1)
        nop
        move.w  2(%a1),%d1
        subq.w  #1,%d4                  | SCB4 du relais : X - 1
        move.w  %d4,(%a1)
        subi.w  #0x80,%d1
        move.w  %d1,2(%a1)
        subi.w  #0x200,%d4              | SCB3 du relais : Y et hauteur, non chaîné
        move.w  %d4,(%a1)
        move.w  %d0,%d1
        andi.w  #0xffbf,%d1
        move.w  %d1,2(%a1)
        bset    #6,%d0
        bne.s   2f
        addq.w  #1,%d4                  | première colonne redessinée par le moteur : la rechaîner au relais
        move.w  %d4,(%a1)
        move.w  %d0,2(%a1)
2:      dbf     %d2,1b
9:      rts
