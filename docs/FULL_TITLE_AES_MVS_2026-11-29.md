# Nouveau titre complet — qualification AES / MVS (29/11/2026)

Ce rapport décrit le build du 29 novembre. L'animation et les tests du kit de révélation du titre figurent dans le [dossier de version](RELEASE_RESTORATION.md#title-reveal-release).

Build : whpdm.zip, 19 652 880 octets, 24 composants, 46 602 240 octets décompressés. SHA-256 du ZIP : `65b64feef5784e0de3eef7df96a4d4a8d01ed2eb4bf647ed0cf5b62d20ac8400`. Les 24 CRC32 et SHA-1 correspondent au XML, contrôle ZIP positif. Audit MAME 0.276 : romset neogeo:whpdm is good. Source de construction : a2ca9724021469ae26d72119e2420b167a6eb54c; scripts de test : 8c16cf50e78729225c8c920ebb120ab7dd43b37f.

## Graphisme et construction

Le visuel approuvé est importé en 256x128 dans une surimpression opaque de 320x224; palette FA, 15 entrées visibles incluant noir, 20 colonnes SCB 355–374, deux motifs de 280 tuiles (560 en tout). Seul le logo est importé, pas les crédits ou les inscriptions générées de la maquette. Le jeu garde ses propres textes. Le TM stock est effacé aux deux adresses FIX 0x73B0/0x73D0 pendant le titre. Le logo est libéré explicitement par les deux sorties de la boucle. La routine se trouve en banque 1 à 0x230200, avec retour banque 0 et SR restauré; le moteur DM n'a pas été modifié. Reflet : 12 images sur 296 (environ 5 s sur NTSC, 5,92 s sur PAL 50 Hz).

Fichier graphique source externe : assets/approved_title.png, 1448x1086, SHA-256 `9bad2e27911227b9aa475f1a753c085b10e366c48e68f73e66125e8f30e826db`. Fourni dans WHPR_nouveau_titre_sources.zip (livrable local, à décompresser à la racine du dépôt). Le connecteur ne téléverse pas ce PNG ni le ZIP ROM directement. Pour reconstruire, définir WHPR_TITLE_PNG si le fichier est ailleurs. prepare_captures.sh requiert désormais cette image et full_title.py génère les deux C-ROM et title_palette.bin. La régénération locale des trois fichiers a été comparée octet par octet avec les entrées du build : identiques. Le précontrôle vérifie la taille de la palette. Les captures WH2 préparées restent nécessaires comme auparavant.

## Banc exécuté sur le ZIP exact

MAME 0.276; BIOS AES officiel japonais (NORMAL), asiatique (DEATHMATCH), MVS européen officiel. Quatre démarrages depuis le titre jusqu'à 241 images actives de combat, sans injection RAM, zéro résidu de logo. Titre AES japonais et MVS européen : 8000 images émulées par session, 526 images normales, 24 de reflet, 2 apparitions, zéro incohérence SCB, TM ou fuite de sprites par session.

Six régressions AES UniBIOS 4.0 : normal_match, stage_16, stage_1b, decor_16, decor_1b, trap_16 : 6/6 PASS. La campagne exhaustive de 38 scénarios n'a pas été rejouée. Les problèmes historiques de clipping et de disparition intra-image ne sont pas déclarés corrigés par ces tests.

## Reboots

Premier essai rejeté : MAME réexécute autoboot_script au reset; les deux pilotes Lua concurrents invalidaient le résultat. Le pilote reboot_driver.lua garde un seul ordonnanceur. Les quatre essais suivants ont été réalisés avec les BIOS officiels, à partir de parties jouées par entrées réelles. Aucun écrit RAM par le banc. Signature banque 0 mesurée : 84e7040e:a4a8acb0; signature banque DM : 0000ec60:002f893a.

| Plateforme | Reset à | Image reset | Image nouveau titre | Banque DM avant | Combat NORMAL après |
|---|---|---:|---:|---:|---:|
| AES Japon | titre (20 sprites actifs) | 2668 | 5226 | 0 | 240 images |
| AES Japon | combat DM | 3936 | 6495 | 7 | 240 images |
| MVS Europe | titre (20 sprites actifs) | 2643 | 5133 | 0 | 240 images |
| MVS Europe | combat DM | 3857 | 6318 | 3 | 240 images |

4/4 PASS. Dans chaque cas signature banque 0 rétablie, flags DM à zéro au titre, zéro résidu de logo en combat, zéro erreur du banc. En AES, capture de l'écran de difficulté après reset depuis DM sans artefact visible. Un reset émulé ne constitue pas une validation sur matériel physique. Les journaux et captures sont dans WHPR_banc_AES_MVS_reboot.zip (livrable local).

Rejouer depuis le dépôt avec un dossier OUT neuf :
```sh
mkdir -p /tmp/whpr-reset
OUT=/tmp/whpr-reset RESET_AT=fight \
WHPR_DRIVE="$PWD/tools/mame/drive.lua" \
DRIVE_SCRIPT="$PWD/tools/mame/test_reboot.lua" \
mame aes -bios japan -cart whpdm -hashpath dist -rompath 'build;work' \
-noreadconfig -noautosave -skip_gameinfo -video none -sound none -nothrottle \
-autoboot_script "$PWD/tools/mame/reboot_driver.lua"
```
Pour MVS remplacer `aes -bios japan -cart whpdm` par `neogeo -bios euro whpdm`. RESET_AT=title ou fight. Les BIOS officiels doivent être disponibles; aucune ROM BIOS n'est fournie par le dépôt.
