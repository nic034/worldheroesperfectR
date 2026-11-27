; Moteur de rejeu de la musique Deathmatch de WH2 (banque 8 de la M1 étendue, exécuté dans la fenêtre 0x8000).
; Le flux (tools/build/build_music.py) contient les écritures YM2610 du pilote de WH2, tic par tic du timer A.
; Arbitrage avec les effets de WHP : le pilote WHP met à 8 l'octet +11h de la structure « musique » d'un canal
; quand un effet le prend, et le rétablit à la fin de l'effet. Tant qu'un canal est pris, le rejeu n'y écrit pas
; (mais tient son ombre à jour) ; quand il est rendu, l'ombre est réécrite (instrument FM, volumes ADPCM).
; Structures musique de WHP : FM1 F980, FM2 F9C0, FM5 F900, FM6 F940, ADPCM-A n FA00+40h*n, ADPCM-B FB80.
        include "rpram.inc"
        org 09040h
        jp rp_find
        jp rp_init
        jp rp_ticks
        jp rp_stop
        jp ssgfix

; A = commande WH2 -> NZ si la piste existe (RP_PTR = entrée de la table)
rp_find: ld c,a
        ld hl,RP_TAB
rf1:    ld a,(hl)
        cp 0ffh
        jr z,rfno
        cp c
        jr z,rfyes
        ld de,8
        add hl,de
        jr rf1
rfno:   xor a
        ret
rfyes:  ld (RP_PTR),hl
        or 1
        ret

; départ de la piste trouvée par rp_find
rp_init: call ssgkill
        ld hl,(RP_PTR)
        inc hl
        ld a,(hl)
        ld (RP_BANK),a
        inc hl
        ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        ld (RP_PTR),de
        ld a,(hl)
        ld (RP_LB),a
        inc hl
        ld e,(hl)
        inc hl
        ld d,(hl)
        ld (RP_LP),de
        ld hl,AVOL
        ld b,7
        xor a
ri1:    ld (hl),a
        inc hl
        djnz ri1
        ld hl,FMSH
        ld b,128
ri2:    ld (hl),a
        inc hl
        djnz ri2
        ld hl,FMSH+4            ; niveaux de sortie (TL) des opérateurs : silence tant que non écrits
        ld c,4
ri3:    ld b,4
ri4:    ld (hl),7fh
        inc hl
        djnz ri4
        ld de,28
        add hl,de
        dec c
        jr nz,ri3
        xor a
        ld (RP_WAIT),a
        ld (RP_MUTE),a
        ld (RP_CNT),a
        inc a
        ld (RP_ACT),a
        ret

; boucle principale : traite les tics en attente
rp_ticks: ld a,(RP_BANK)
        in a,(0ah)
        call chkmute
rt1:    di
        ld a,(RP_CNT)
        or a
        jr z,rt9
        dec a
        ld (RP_CNT),a
        ei
        call rp_one
        ld a,(RP_ACT)
        or a
        jr nz,rt1
        jr rt8
rt9:    ei
rt8:    ld a,6                  ; fenêtre 0xC000 rendue au pilote de WHP
        in a,(0ah)
        ret

rp_one: ld a,(RP_WAIT)
        or a
        jr z,ro0
        dec a
        ld (RP_WAIT),a
        ret
ro0:    ld hl,(RP_PTR)
ro1:    ld a,(hl)
        inc hl
        cp 0c0h
        jr nc,rohi
        ld d,a
        ld e,(hl)
        inc hl
        cp 30h
        jr c,row0               ; < 30h : ports 4/5
        and 3
        jr z,ro1m               ; FM, R & 3 = 0 : ports 6/7, registre R + 1
        cp 3
        jr z,ro1p               ; FM, R & 3 = 3 : ports 6/7, registre R - 1
row0:   push hl
        call wr0
        pop hl
        jr ro1
ro1m:   inc d
        jr row1
ro1p:   dec d
row1:   push hl
        call wr1
        pop hl
        jr ro1
rohi:   cp 0e0h
        jr nc,romark
        sub 0c0h                ; Cn : registre ADPCM-A b1regs[n]
        push hl
        ld hl,b1regs
        add a,l
        ld l,a
        jr nc,rohi1
        inc h
rohi1:  ld d,(hl)
        pop hl
        ld e,(hl)
        inc hl
        jr row1
romark: jr z,roend
        cp 0e1h
        jr z,rowait
        cp 0e2h
        jr z,robank
        cp 0e3h
        jr z,roloop
        xor a                   ; fin ou octet inconnu : arrêt
        ld (RP_ACT),a
        ret
roend:  ld (RP_PTR),hl
        ret
rowait: ld a,(hl)
        inc hl
        ld (RP_WAIT),a
        ld (RP_PTR),hl
        ret
robank: ld a,(RP_BANK)
        inc a
        ld (RP_BANK),a
        in a,(0ah)
        ld hl,0c000h
        jr ro1
roloop: ld a,(RP_LB)
        ld (RP_BANK),a
        in a,(0ah)
        ld hl,(RP_LP)
        jr ro1

b1regs: db 00h,01h,08h,09h,0ah,10h,11h,12h,18h,19h,1ah,20h,21h,22h,28h,29h,2ah

; A = numéro de bit de RP_MUTE -> retenue si le canal est pris par un effet
mutd:   ld b,a
        inc b
        ld a,(RP_MUTE)
md1:    rrca
        djnz md1
        ret

; écriture ports 4/5 : D = registre, E = valeur
wr0:    ld a,d
        cp 28h
        jr z,w0key
        cp 30h
        jr nc,w0fm
        cp 10h
        jr c,o0x
        cp 1ch
        jr z,w0flg
        jr nc,o0x               ; 1Dh-2Fh : réglages communs (LFO, timer A)
        ld hl,BSH               ; 10h-1Bh : ADPCM-B
        cp 11h
        jr z,w0bs
        inc hl
        cp 19h
        jr z,w0bs
        inc hl
        cp 1ah
        jr z,w0bs
        inc hl
        cp 1bh
        jr nz,w0bm
w0bs:   ld (hl),e
w0bm:   ld a,7
        call mutd
        ret c
        jr o0x
w0flg:  ld a,(RP_MUTE)          ; drapeaux de fin : rien si l'un des canaux visés est pris
        ld b,a
        and 80h
        and e
        ret nz
        ld a,b
        rrca
        rrca
        rrca
        rrca
        and 7
        and e
        ret nz
        jr o0x
w0key:  ld a,e
        and 7
        cp 1
        ld a,0
        jr z,w0k
        ld a,e
        and 7
        cp 2
        ld a,1
        jr z,w0k
        ld a,e
        and 7
        cp 5
        ld a,2
        jr z,w0k
        ld a,e
        and 7
        cp 6
        ld a,3
        jr nz,o0x
w0k:    call mutd
        ret c
        jr o0x
w0fm:   ld a,d
        and 3
        cp 1
        ld c,0
        jr z,w0f
        cp 2
        ld c,1
        jr nz,o0x
w0f:    call shfm
        ld a,c
        call mutd
        ret c
o0x:    di
        ld a,d
        out (4),a
        ld a,e
        nop
        nop
        out (5),a
        ei
        ret

; écriture ports 6/7
wr1:    ld a,d
        or a
        jr z,w1key
        cp 08h
        jr c,o1x                ; 01h-07h : réglages communs (niveau total ADPCM-A)
        cp 10h
        jr c,w1vol
        cp 30h
        jr c,w1adr
        and 3
        cp 1
        ld c,2
        jr z,w1f
        cp 2
        ld c,3
        jr nz,o1x
w1f:    call shfm
        ld a,c
        call mutd
        ret c
        jr o1x
w1key:  ld a,(RP_MUTE)          ; déclenchement / arrêt ADPCM-A : canaux pris retirés
        rrca
        rrca
        rrca
        rrca
        and 7
        cpl
        and e
        ld e,a
        and 7
        ret z
        jr o1x
w1vol:  sub 8
        ld c,a
        ld b,0
        ld hl,AVOL
        add hl,bc
        ld (hl),e
        ld a,c
        add a,4
        call mutd
        ret c
        jr o1x
w1adr:  and 7
        add a,4
        call mutd
        ret c
o1x:    di
        ld a,d
        out (6),a
        ld a,e
        nop
        nop
        out (7),a
        ei
        ret

; ombre FM : C = canal (0 FM1, 1 FM2, 2 FM5, 3 FM6), D = registre, E = valeur
shfm:   ld a,d
        cp 0a0h
        jr c,sf1
        cp 0b0h
        ret c                   ; fréquences : réécrites à chaque note
        rrca
        rrca
        and 3fh
        sub 16                  ; B0h -> 28, B4h -> 29
        jr sf2
sf1:    rrca
        rrca
        and 3fh
        sub 12                  ; 30h -> 0 ... 9Ch -> 27
sf2:    ld l,a
        ld a,c
        rrca
        rrca
        rrca
        and 0e0h
        add a,l
        add a,FMSH & 0ffh
        ld l,a
        ld h,FMSH / 256
        ld (hl),e
        ret

; canaux pris ou rendus par les effets de WHP ; réécrit l'ombre des canaux rendus
chkmute: ld b,0
        ld a,(0f991h)
        cp 8
        jr nz,cm1
        set 0,b
cm1:    ld a,(0f9d1h)
        cp 8
        jr nz,cm2
        set 1,b
cm2:    ld a,(0f911h)
        cp 8
        jr nz,cm3
        set 2,b
cm3:    ld a,(0f951h)
        cp 8
        jr nz,cm4
        set 3,b
cm4:    ld a,(0fa11h)
        cp 8
        jr nz,cm5
        set 4,b
cm5:    ld a,(0fa51h)
        cp 8
        jr nz,cm6
        set 5,b
cm6:    ld a,(0fa91h)
        cp 8
        jr nz,cm7
        set 6,b
cm7:    ld a,(0fb91h)
        cp 8
        jr nz,cm8
        set 7,b
cm8:    ld a,(RP_MUTE)
        ld c,a
        ld a,b
        ld (RP_MUTE),a
        cpl
        and c
        ret z
        ld b,a
        ld c,0
        bit 0,b
        call nz,rfm
        ld c,1
        bit 1,b
        call nz,rfm
        ld c,2
        bit 2,b
        call nz,rfm
        ld c,3
        bit 3,b
        call nz,rfm
        ld c,0
        bit 4,b
        call nz,rav
        ld c,1
        bit 5,b
        call nz,rav
        ld c,2
        bit 6,b
        call nz,rav
        bit 7,b
        call nz,rbb
        ret

rfm:    push bc
        ld a,c
        rrca
        rrca
        rrca
        and 0e0h
        add a,FMSH & 0ffh
        ld l,a
        ld h,FMSH / 256
        ld a,c
        and 1
        inc a
        ld d,a                  ; canal dans la banque (1 ou 2)
        ld a,c
        and 2
        add a,4
        ld c,a                  ; port d'adresse 4 ou 6
        ld a,30h
        add a,d
        ld e,a
        ld b,28
rf2:    ld a,e
        call oc
        inc hl
        ld a,e
        add a,4
        ld e,a
        djnz rf2
        ld a,0b0h
        add a,d
        call oc
        inc hl
        ld a,0b4h
        add a,d
        call oc
        pop bc
        ret
oc:     di
        out (c),a
        inc c
        ld a,(hl)
        nop
        out (c),a
        dec c
        ei
        ret

rav:    push bc
        ld b,0
        ld hl,AVOL
        add hl,bc
        ld e,(hl)
        ld a,8
        add a,c
        ld d,a
        call o1x
        pop bc
        ret

rbb:    push bc
        ld hl,BSH
        ld d,11h
        ld e,(hl)
        call o0x
        inc hl
        ld d,19h
        ld e,(hl)
        call o0x
        inc hl
        ld d,1ah
        ld e,(hl)
        call o0x
        inc hl
        ld d,1bh
        ld e,(hl)
        call o0x
        pop bc
        ret

; fin du rejeu : notes FM relâchées, ADPCM-B arrêté, ADPCM-A 0-2 coupés (canaux non pris par un effet)
rp_stop: ld a,(RP_ACT)
        or a
        ret z
        xor a
        ld (RP_ACT),a
        ld a,(RP_MUTE)
        ld b,a
        ld c,1
        bit 0,b
        call z,koff
        ld c,2
        bit 1,b
        call z,koff
        ld c,5
        bit 2,b
        call z,koff
        ld c,6
        bit 3,b
        call z,koff
        bit 7,b
        jr nz,rs1
        ld d,10h
        ld e,1
        call o0x
        ld e,0
        call o0x
rs1:    ld a,b
        rrca
        rrca
        rrca
        rrca
        cpl
        and 7
        ret z
        or 80h
        ld e,a
        ld d,0
        jp o1x
koff:   ld d,28h
        ld e,c
        jp o0x

; ---- Effets SSG de WH2 (commandes 0xEB-0xEE : séquence n sur les canaux A et B) ----
; Le pilote de WHP vient de lancer l'effet avec SES séquences n (table (2E08h)) ; on recopie celles de WH2 dans
; SSGBUF et on y pointe les canaux (structure FF00/FF40/FF80, mot +0 = position dans la séquence).
; Seulement hors rejeu de musique WH2 (SSGBUF est dans l'ombre FM du rejeu) et pour la table principale de WH2.
ssgfix: ld a,(ENT)
        or a
        ret nz
        ld a,(RP_ACT)
        or a
        ret nz
        ld a,(CMDALT)
        or a
        ret nz
        ld a,(CMDSAV)
        ld c,a
        ld hl,SSG_TAB
sg1:    ld a,(hl)
        or a
        ret z
        inc hl
        ld b,(hl)
        inc hl
        cp c
        jr z,sg3
sg2:    inc hl
        ld e,(hl)
        ld d,0
        inc hl
        add hl,de
        djnz sg2
        jr sg1
sg3:    ld a,10h                ; masque de bruit du canal B : 10h dans WH2 (table 0x01EF), 0Ah dans WHP (0x01F5),
        ld (0ff53h),a           ; qui laisse le son du canal B coupé ; rendu à 0Ah par la commande de WHP suivante
        ld de,SSGBUF
sg4:    ld a,(hl)
        inc hl
        push hl
        ld l,a
        ld h,0ffh
        ld (hl),e
        inc hl
        ld (hl),d
        pop hl
        ld a,(hl)
        inc hl
        push bc
        ld c,a
        ld b,0
        ldir
        pop bc
        djnz sg4
        ret

; départ d'une musique WH2 : un effet SSG de WH2 encore en cours lirait l'ombre FM -> fin de séquence
ssgkill: ld hl,0ff01h
        call sgk1
        ld l,41h
        call sgk1
        ld l,81h
sgk1:    ld a,(hl)
        cp SSGBUF/256
        ret nz
        ld (hl),SSGEND/256
        dec hl
        ld (hl),SSGEND&0ffh
        inc hl
        ret
