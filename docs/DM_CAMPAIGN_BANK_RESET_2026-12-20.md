# Réinitialisation de campagne Death Match entre deux combats (20 décembre 2026)

## Symptôme et cause

Dans la ROM compacte avant correction, une victoire solo sur Jungle (stage WHP
`0x18`, banque 4) peut ramener au BIOS au chargement du combat suivant. Un
parcours AES sans saisie après le résultat donne : premier combat image 2229,
résultat 3874, prochain écran VS vers 4800, sélection de la banque 2 à 4940,
puis état du jeu remis à zéro à 4976. Le même parcours échoue avec la ROM
publiée précédente (`work/hud-visual/rom_media/whpdm.zip`) : le défaut est
antérieur aux derniers changements de la banque OilGuard.

L'observateur natif MAME a relevé une exception 68000 `CPU_LINE_F` (vecteur
11), opcode `0xFFFF`, PC `$2FFEE8`, à l'image écran 4939. Il n'a relevé ni
réinitialisation de la machine MAME ni retard de watchdog. `$2FFEE8` est le
classificateur raster propre à Jungle dans la banque 4 ; cette adresse contient
`0xFFFF` après passage à la banque 2. La RAM `$10EB0C` contenait encore
`$002FFEE8` au moment où `st_hook` écrivait la nouvelle banque. Une interruption
peut survenir avant que l'initialiseur du nouveau stage ne remplace ce pointeur.
Le stage `0x17` conserve de même un classificateur propre à la banque 4,
`$002F7DAE`.

## Correction proposée

`B2_STAGE` s'exécute dans l'ancienne banque, avant que `st_hook` publie la
nouvelle. Dans les banques qui hébergent les stages `0x17`/`0x18`, il remet le
mot bas du pointeur raster à `$9E3E`, adresse du classificateur natif présente
dans chaque banque de combat. Les six octets à `$2F9796` passent de
`42 AE DF 7A 70 00` (`clr.l DM_GLIDE ; moveq #0,d0`) à
`3D 7C 9E 3E 6B 0E` (`move.w #$9E3E,$6B0E(a6)`). Le nettoyage de `RASOK`
qui précède est conservé. La longueur, les symboles suivants, P1 et les autres
banques de la ROM compacte ne changent pas.

Cette substitution repose sur trois invariants : le mot haut du pointeur vaut
`$002F` à la sortie des stages concernés ; `DM_GLIDE` est déjà nul (ses
écritures de combat sont réservées au stage `0x15`) ; `st_hook` initialise `d0`
avant son unique appel à `B2_STAGE`. Les entrées instrumentées de banque 4
sur AES et MVS pour les stages `0x17` et `0x18` ont chacune montré
`DM_GLIDE=0`, `d0=0` et le mot haut `$002F`. Les assertions de construction
vérifient les six octets attendus, y compris dans la configuration à banques
non compactes.

## Vérification ciblée

Le banc utilise MAME 0.276 avec BIOS AES Asia ou MVS Euro, une première
victoire accélérée en ramenant la vie et le compteur de chutes de J2 à 2,
sans nouvelle entrée de manette après le résultat. Les traces et scripts de
diagnostic sont sous `work/campaign_reset/` ; la ROM d'essai est
`work/campaign_reset/candidate/whpdm.zip`. Les parties suivantes ont atteint
une deuxième victoire :

| Profil | Premier stage | Deuxième combat | Résultat 2 | Exceptions CPU / resets / erreurs de fenêtre banque |
| --- | --- | --- | ---: | ---: |
| AES | Jungle `0x18` | image 5175, banque 2 | image 6026 | 0 / 0 / 0 |
| AES | Spike `0x17` | image 4395, banque 3 | image 5240 | 0 / 0 / 0 |
| MVS | Spike `0x17` | image 4395, banque 3 | image 5240 | 0 / 0 / 0 |
| MVS | Jungle `0x18` | image 4713, banque 3 | image 5525 | 0 / 0 / 0 |

Le candidat P2 ne diffère de la ROM compacte QA_A qu'aux six positions brutes
`0x3F9796..0x3F979B`. SHA-256 P2 :
`5da46d7101ed44fd7c6f6465db20ec20c2079955ce3909f4ce1cba3174235ff8` ;
SHA-1 : `d242ef038acb29d8e8612ccccdeb686529bf95e2` ; CRC32 : `df972c94`.
L'assemblage des banques compactes comparé à la base de construction gelée
ne change que ces six octets en banque 4 ; les banques 2, 3, 5 et 6 sont
identiques. La construction non compacte réussit également.

Ces essais ciblent le changement de banque après une première victoire ; ils
ne qualifient pas encore toutes les issues de campagne, les fins, ni la
compatibilité sur matériel physique. La matrice de combats et de fins est
suivie par un banc distinct.
