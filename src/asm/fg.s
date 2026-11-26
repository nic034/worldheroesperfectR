| Premier plan de WH2 (piliers de l'entrepôt WH2 0x12, chaînes de l'usine WH2 0x13) : objets du second pool de WHP
| (allocateur 0xF69C, carte 0x107100, base 0x107206 = 300). Le moteur de sprites de WHP les déplace pendant l'image
| (lignes 112-234) : un sprite haut de tout l'écran était coupé en deux à la ligne de l'écriture dès que la caméra
| bougeait. WH2 écrit ces positions pendant le VBL.
| Correction : chaque objet du pool reçoit une colonne de plus, placée devant lui (le « relais » : 1 pixel de large,
| tuile vide 0x10). Sa première colonne est chaînée au relais ; le matériel ignore alors la position qu'y écrit le moteur
| et prend celle du relais, que le VBL recopie depuis la première colonne (Y, hauteur, X - 1).
| Code indépendant de sa position, placé dans les banques de ces stages ; appelé par le code de stage de WH2 porté
| (appel de l'allocateur WH2 0x20B4A2, qui visait 0xF69C) et par B2_VBL. Les autres objets du pool (portraits de WHP)
| gardent l'allocateur d'origine.
        .equ    FGN,0x10eb40            | nombre de relais (mot), remis à zéro par B2_INIT
        .equ    FGS,0x10eb42            | emplacements des relais (mots)
        .equ    FGMAX,8
        .section .fg,"ax"
        bra.w   alloc
        bra.w   vbl
| Entrée : d0 = nombre de colonnes, a5 = objet. Sortie comme 0xF69C : Z = 1 et d0 = 0 si réussi (d0 = -1 sinon).
alloc:  cmpi.w  #FGMAX,FGN
        bcc.s   9f                      | table pleine : allocation normale
        move.w  %d0,-(%sp)
        addq.w  #1,%d0
        jsr     0xf69c
        bne.s   8f
        move.w  (%sp)+,%d0
        move.b  %d0,0x1e(%a5)           | la libération (0xF73A) rend les colonnes de l'objet, pas le relais
        move.w  0x1c(%a5),%d1           | relais
        addq.w  #1,0x1c(%a5)            | l'objet commence après
        move.w  FGN,%d0
        add.w   %d0,%d0
        lea     FGS,%a0
        move.w  %d1,0(%a0,%d0.w)
        addq.w  #1,FGN
        move.w  %sr,-(%sp)
        ori.w   #0x0700,%sr             | pas d'interruption ligne à ligne au milieu d'une écriture VRAM
        lea     0x3c0000,%a0
        move.w  #1,4(%a0)
        move.w  %d1,%d0
        addi.w  #0x8000,%d0
        move.w  %d0,(%a0)
        move.w  #0x00ff,2(%a0)          | SCB2 : 1 pixel de large, pleine hauteur
        addi.w  #0x200,%d0
        move.w  %d0,(%a0)
        clr.w   2(%a0)                  | SCB3 : hauteur nulle jusqu'au premier VBL
        lsl.w   #6,%d1
        move.w  %d1,(%a0)
        moveq   #31,%d1
1:      move.w  #0x10,2(%a0)            | SCB1 : tuile vide 0x10, palette 0
        clr.w   2(%a0)
        dbf     %d1,1b
        move.w  (%sp)+,%sr
        moveq   #0,%d0
        rts
8:      addq.l  #2,%sp
        moveq   #-1,%d0
        rts
9:      jmp     0xf69c
| Appelé dans le VBL, interruptions masquées.
vbl:    move.w  FGN,%d2
        beq.s   9f
        subq.w  #1,%d2
        lea     FGS,%a0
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
        btst    #6,%d0
        bne.s   2f
        addq.w  #1,%d4                  | première colonne redessinée par le moteur : la rechaîner au relais
        move.w  %d4,(%a1)
        ori.w   #0x40,%d0
        move.w  %d0,2(%a1)
2:      dbf     %d2,1b
9:      rts
