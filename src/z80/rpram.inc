; RAM de l'extension Z80 de WHP R (zone FC00-FDFF que le pilote de WHP n'écrit pas en jeu ;
; seule sa commande F2, jamais envoyée dans les parcours relevés, y sauvegarde l'état de la musique)
; FC00-FD3F : code de ext.asm recopié au démarrage ; FDF0-FDF7 : variables de la banque de sons WH2.
RP_ACT:  equ 0fd40h             ; 1 = rejeu de musique WH2 en cours
RP_CNT:  equ 0fd41h             ; débordements du timer A non encore traités (compté par l'interruption)
RP_WAIT: equ 0fd42h             ; tics vides restant à attendre
RP_BANK: equ 0fd43h             ; banque de 8 Ko du flux (fenêtre 0xC000-0xDFFF, port 0x0A)
RP_PTR:  equ 0fd44h             ; position dans la fenêtre (2 octets)
RP_LB:   equ 0fd46h             ; début de boucle : banque
RP_LP:   equ 0fd47h             ; début de boucle : position (2 octets)
RP_MUTE: equ 0fd49h             ; canaux pris par un effet de WHP : bits 0-3 FM 1/2/5/6, 4-6 ADPCM-A 0-2, 7 ADPCM-B
CMDALT:  equ 0fd4ah             ; commande reçue par la table alternative de WH2 (FC/FD actifs)
CMDSAV:  equ 0fd4bh             ; commande WH2 reçue
AVOL:    equ 0fd4ch             ; ombre : volume / panoramique ADPCM-A 0-2 (3 octets)
BSH:     equ 0fd4fh             ; ombre : ADPCM-B registres 11h, 19h, 1Ah, 1Bh (4 octets)
FMSH:    equ 0fd60h             ; ombre FM : 4 canaux x 32 octets (30 registres : 30h-9Ch par opérateur, B0h, B4h)
SSGBUF:  equ 0fd60h             ; séquences SSG de WH2 en cours (64 octets au plus, dans FMSH : hors rejeu seulement)
SSG_TAB: equ 09600h             ; séquences SSG de WH2 par commande (build_snd.py) : cmd, nb, {ix bas, long, octets}, fin 0
SSGEND:  equ 0622ah             ; octet FFh de la M1 de WHP (fin de séquence de ses emplacements vides 8-15)
ENT:     equ 0fdf2h             ; entrée de commande WH2 copiée (4 octets)
RP_CODE: equ 09040h             ; points d'entrée du moteur (banque 8, fenêtre 0x8000) : +0 recherche, +3 départ, +6 tics, +9 arrêt
RP_TAB:  equ 09000h             ; table des pistes (8 octets par piste, fin = FFh)
