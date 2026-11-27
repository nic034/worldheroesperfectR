; Extension du pilote son ADK de WHP (recopiée en RAM à FC00 au démarrage) : banque de commandes WH2 et musique WH2
; Préfixe 0x04 + n° de commande WH2 -> entrée de la table WH2 (copiée), échantillon WH2 (adresses converties).
; Entrée de type 40h (musique) reçue par la table alternative (après FC) : rejeu de la piste WH2 (rp.asm, banque 8).
        include "rpram.inc"
EXTPEND: equ 0fdf0h
USESMP:  equ 0fdf1h
SMP:     equ 0fdf6h
        org 0fc00h
        jp hook1                ; FC00 : 0x046D, commande < F0h
        jp hook2                ; FC03 : 0x05EF, échantillon de l'entrée
        jp tramp                ; FC06 : 0x0156, boucle principale
        jp irqa                 ; FC09 : 0x0E25, débordement du timer A
        jp mstart               ; FC0C : 0x048F, départ d'une musique de WHP
        jp ffhook               ; FC0F : commande FF (table 0x0ABC)
hook1:  push af
        ld a,(EXTPEND)
        or a
        jr nz,doext
        pop af
        cp 4
        jr z,setpend
        push af                 ; commande de WHP (hors préfixe) : masque de bruit du canal SSG B rendu à WHP s'il
        ld a,(0ff53h)           ; vaut encore le 10h posé par ssgfix pour un effet de WH2 (toute autre valeur est
        cp 10h                  ; celle du pilote de WHP : laissée telle quelle)
        jr nz,h1k
        ld a,0ah
        ld (0ff53h),a
h1k:    pop af
        ld l,a
        ld h,0
        ret
setpend: ld a,1
        ld (EXTPEND),a
        pop hl
        ret
doext:  xor a
        ld (EXTPEND),a
        pop af
        ld c,a
        ld (CMDSAV),a
        di
        ld a,8
        in a,(0bh)
        ld l,c
        ld h,0
        add hl,hl
        add hl,hl
        ld de,08200h            ; table principale WH2
        ld a,(0f81fh)           ; FC/FD actifs -> table alternative WH2 (comme le pilote)
        ld (CMDALT),a
        or a
        jr z,tmain
        cp 0fdh
        jr z,talt
        xor a
        ld (0f81fh),a
talt:   ld de,08c00h
tmain:  add hl,de
        ld de,ENT
        ld bc,4
        ldir
        ld a,(ENT+2)
        ld l,a
        ld h,0
        add hl,hl
        ld d,h
        ld e,l
        add hl,hl
        add hl,de
        ld de,08600h
        add hl,de
        ld de,SMP
        ld bc,6
        ldir
        ld a,2
        in a,(0bh)
        ei
        ld a,(ENT)
        cp 40h
        jr z,music
        or a
        jr z,go
        bit 7,a
        jr nz,go
        xor a
        ld (ENT+2),a
        ld a,(ENT+1)
        and 7fh
        ld (ENT+1),a
        ld a,1
        ld (USESMP),a
go:     pop hl
        ld hl,ENT
        di                      ; pas d'interruption entre le départ de l'effet et la pose des séquences de WH2
        call 048ch
        di
        ld a,8
        in a,(0bh)
        call RP_CODE+12         ; ssgfix : effets SSG de WH2 joués avec les séquences de WH2
        ld a,2
        in a,(0bh)
        ei
        ret
music:  ld a,(CMDALT)           ; musique WH2 : seulement les pistes rejouables (table alternative)
        or a
        jr z,drop
        di
        ld a,8
        in a,(0bh)
        ld a,(CMDSAV)
        call RP_CODE            ; rp_find
        ld a,2
        in a,(0bh)
        ei
        jr z,drop
        call rpstop
        call 0c86h              ; arrêt de la musique de WHP (comme son départ de musique 0x04E1), effets conservés
        di
        ld a,8
        in a,(0bh)
        call RP_CODE+3          ; rp_init
        ld a,2
        in a,(0bh)
        ei
drop:   pop hl
        ret
hook2:  ld a,(USESMP)
        or a
        jr z,h2n
        xor a
        ld (USESMP),a
        ld hl,SMP
        ret
h2n:    ld hl,(2e04h)
        ret

; boucle principale : traitement musical de WHP, puis tics du rejeu
tramp:  call 0e56h
        ld a,(RP_ACT)
        or a
        ret z
        ld a,(RP_CNT)
        or a
        ret z
        ld a,8
        in a,(0bh)
        call RP_CODE+6          ; rp_ticks
        ld a,2
        in a,(0bh)
        ret

; interruption, débordement du timer A : compteur de WHP et compteur du rejeu
irqa:   ld hl,0f832h
        inc (hl)
        ld hl,RP_CNT
        inc (hl)
        jp 0e42h

; une musique de WHP part, ou commande FF : fin du rejeu
mstart: call rpstop
        jp 04a5h
ffhook: call rpstop
        jp 0b7eh

; fin du rejeu (rp_stop, banque 8)
rpstop: di
        ld a,8
        in a,(0bh)
        call RP_CODE+9
        ld a,2
        in a,(0bh)
        ei
        ret
