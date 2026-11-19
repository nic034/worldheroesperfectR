; Extension du pilote son ADK de WHP : banque de commandes WH2
; Préfixe 0x04 + n° de commande WH2 -> entrée de la table WH2 (copiée), échantillon WH2 (adresses converties)
EXTPEND: equ 0fdf0h
USESMP:  equ 0fdf1h
ENT:     equ 0fdf2h
SMP:     equ 0fdf6h
        org 0fc00h
hook1:  push af
        ld a,(EXTPEND)
        or a
        jr nz,doext
        pop af
        cp 4
        jr z,setpend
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
        di
        ld a,8
        in a,(0bh)
        ld l,c
        ld h,0
        add hl,hl
        add hl,hl
        ld de,08200h            ; table principale WH2
        ld a,(0f81fh)           ; FC/FD actifs -> table alternative WH2 (comme le pilote)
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
        jr z,drop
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
        jp 048ch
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
