# Architecture du portage — World Heroes Perfect R

Règle du projet : **toujours le choix fidèle à WH2 ; dans le doute, porter et optimiser.** Tout écart est signalé.

## 1. Pourquoi c'est possible
WHP est construit sur le même moteur que WH2 :
- routines identiques (création d'objet WH2 0x200942 = WHP 0x9B58, physique WH2 0x200A30 = WHP 0x9C46, tri 0x20081A = 0x99EA…),
- même base RAM a6 = 0x108000, mêmes variables ($3408 joueurs en jeu, $3005 stage, $4100/$4104 bornes du terrain, file son $402-$406, compteur d'images $204),
- même pilote son Z80 ADK (WH2 v8.5 de 1992, WHP v8.8.7 de 1995).

## 2. Mémoire programme
- P1 conserve les 2 Mio de la cartouche d’origine. Un Mio reste mappé à partir de `0x000000` et le second Mio est accessible par le sélecteur 0 dans la fenêtre `0x200000–0x2FFFFF`. Les correctifs et les relais dans P1 incluent le crochet `0x00FFC8` (MODE SELECT), le crochet `0x01AE24` (R du titre) et la neutralisation du drapeau debug à `0x048AEE`.
- Code ajouté dans la P1 : blocs d'affichage debug morts gardés par `tst.b $30CD(a6)` (0x4D564-0x4DA18, morceaux de 58-60 octets). Utilisés : 0x4D76C (stub MODE SELECT), 0x4D7B8 + 0x4D802 (R du titre).
- La P2 compacte ajoute six banques d’un Mio, sélectionnées par les valeurs 1 à 6 du registre `0x2FFFF0`. La banque 1 contient la zone haute de WH2 et le code bas de WH2 relogé. Les banques 2 à 6 fournissent le code et les données des arènes Death Match. Le build historique de 9 Mio sélectionne les valeurs 1 à 7. [Plan des fenêtres et offsets du conteneur](../README.md#rom-architecture).
  - 0x40000-0x4FFFF → +0x200000 (MODE SELECT 0x4220A → 0x24220A, roulette, textes),
  - 0x8000-0x1FFFF → +0x248000 (son 0xAA26, textes 0xDFEE, routines d'objets du PLAYER SELECT WH2…),
  - relogement par fermeture d'appels (`tools/analyse/ms_full.py`), descripteurs d'objets inline (0x200942, pointeur de routine à +8), tables de pointeurs (0x42546, 0x48236, 0x49E1C, 0x4BEFA) ; un opérande n'est relogé que s'il apparaît comme valeur dans l'instruction désassemblée (évite les faux positifs à cheval sur deux opérandes, ex. `move.w #1,$3C0004`).
  - 0x230000 : trampolines tuiles ; 0x231000 : entrée/sortie de contexte + données d'état WH2.

## 3. Changement de contexte (MODE SELECT)
Entrée (`ms_enter`) :
1. sauvegarde en 0x105000 des zones RAM touchées par l'écran WH2 (mesurées sous MAME, ~1,1 Ko),
2. chargement de l'état WH2 relevé au saut vers 0x4220A : globales, couches de fond (0x108200), listes (0x109000), objets actifs (0x100000-0x1030FF, routines relogées),
3. on garde l'état vivant de WHP : $3408 (joueurs), $3006 (langue), $422C (minuterie), et $4131 = choix précédent,
4. palettes WH2 (banque 1) et VRAM sprites WH2 (fond déjà dessiné, restes WHP effacés).

`tools/mame/w6.lua` relève la RAM, les palettes et les mots VRAM au même point. La VRAM est lue via l'état de sauvegarde `m_videoram` du LSPC, sans écrire dans les registres vidéo. La compilation rejoue les 64 mots SCB1 de chaque sprite de hauteur non nulle, y compris les colonnes chaînées. Elle pose le bit 6 de chaque attribut comme le font les trampolines de tuiles. Elle charge SCB2 et SCB4, puis SCB3 pour les 381 sprites afin d'écraser aussi les positions inactives. La couche FIX et les listes de sprites par ligne restent hors de la reconstruction.

Chaque bloc est codé en mots big-endian avec l'adresse VRAM, le nombre de mots moins un et les valeurs. Le mot `0xffff` termine la liste. Le contexte doit tenir dans 0x231000–0x23FFFF pour préserver le code relogé à partir de 0x240000.

Références consultées le 22/11/2026. [NeoGeo Development Wiki – Sprites](https://wiki.neogeodev.org/index.php/Sprites) et [pilote de sprites de MAME 0.264](https://github.com/mamedev/mame/blob/mame0264/src/mame/neogeo/neogeo_spr.cpp).
Sortie (`ms_exit`) : résultat → 0x105F00 / 0x105F01, RAM WHP rétablie sauf $3408 vivant, objets désactivés.
Stub : si un joueur a rejoint pendant l'écran, retour au PLAYER SELECT (comme WH2 0x188C8).

## 4. Graphismes
- Tuiles WH2 à C-ROM +0x2000000 → bit 18 du numéro de tuile ; 61 sites d'écriture (`tools/build/tile_sites.txt`) passent par des trampolines `ori.w #$40` sur le mot d'attribut.
- Trame du MODE SELECT : tuiles 0xA452+col+8*ligne repeintes (« PERFECT » issu du logo WHP).
- Message du tirage au sort du MODE SELECT à 2 joueurs (« IN THE EVENT … », chaîne WH2 0x4BE6E, banque 1) : la routine WH2 0x44A74 affiche des tuiles FIX 0x8xx, palette A. Dans la S-ROM de WHP, ces tuiles sont une autre police, transparente : le texte sortait illisible. `build_ms.py` recopie les glyphes WH2 utilisés par la chaîne (22 au plus) dans des tuiles FIX vides et jamais écrites de WHP (0x814-0x81F, 0x8D8-0x8DF, relevé `fixtiles.lua`). Il renumérote la chaîne en conséquence (`ms_s1patch.json`, appliqué par `mkp.py`). Cadre de la boîte (six chaînes 0x44BEA-0x44CFE, code FC 54 = palette 5, tuiles 0x40D-0x42F) : ces tuiles de WHP ont un autre dessin et servent au cadre de WHP (0x99D2). Les 9 glyphes de WH2 sont recopiés en page 5, dans des tuiles vides jamais écrites (0x55E-0x560, 0x57D-0x57F = codes ^ _ ` } ~ DEL de la police, 0x514, 0x51F, 0x58C). Les chaînes passent en FC 55. Capture comparée à WH2 : boîte identique au pixel près (28/11).
- R du titre : tuiles 0x18000-0x18005, sprites 378-379, palette 0x4F (index 13 = rouge pur affiché).
- C-ROM de WH2 élaguées à la construction (`mkp.py`, liste `tools/build/dm/wh2_tuiles.txt`, outil `tools/analyse/wh2tiles.py`).

## 5. Sons WH2

**Côté 68000** (`src/asm/snd68.s`, 0x230100) : la copie relogée de WH2 écrivait dans sa propre file son (`$2B0`), que WHP ne vide jamais. L'appel WH2 0x200A52 est détourné vers `t_snd`, qui pousse dans la file WHP (0x9C66). Toute commande WH2 0x04-0xEE est précédée du préfixe **0x04** (« commande WH2 suit »).

**Côté Z80** (`src/z80/ext.asm`, copié en RAM 0xFC00 au démarrage par un chargeur logé dans les trous des RST) :
- crochet 1 (0x046D) : préfixe 0x04 → drapeau ; à la commande suivante, banque 8 ouverte sur la fenêtre 0x8000 (port 0x0B), lecture de l'entrée WH2 (table principale 0x8200 ou table alternative 0x8C00), copie de l'entrée et de l'échantillon converti, banque 2 rendue, puis branchement dans le pilote WHP (0x048C) ;
- crochet 2 (0x05EF) : si l'échantillon vient de WH2, pointeur sur la copie au lieu de `(0x2E04)`.
- effets SSG de WH2 (0xEB-0xEE) : après le départ de l'effet par WHP, `ssgfix` (banque 8) recopie les séquences de WH2 en RAM (0xFD60) et y pointe les canaux A et B ; masque de bruit du canal B mis à la valeur de WH2 (0x10) jusqu'à la commande de WHP suivante ;
- type 0x40 (musique WH2), table alternative : rejeu de la piste (`src/z80/rp.asm`, voir [DEATHMATCH_COMBAT.md](DEATHMATCH_COMBAT.md#musique-wh2-des-stages-dm--portée-2511)) ; autres entrées 0x40 ignorées ;
- table de sauts en FC00 (crochets 0x046D, 0x05EF, boucle principale 0x0156, interruption du timer A 0x0E25, départ de musique WHP 0x048F, commande FF).

**Données** (`tools/build/build_snd.py`) : M1 256 Ko (MAME ne banque pas au-delà), banque 8 = extension + table de commandes WH2 (0x644A) + table d'échantillons convertie + table alternative (0x680A) + table des pistes et moteur de rejeu ; 0x21800-0x3FFFF flux musicaux (`build_music.py`). Échantillons : 112 déjà présents dans les V-ROM WHP (réutilisés), 136 ajoutés dans `dm-v4` (0x600000+).

**Vérifié** (trace MAME) : `68k→Z80 04 E2` → `ADPCM-A canal 5 départ 0x6BE400` (voix « DEATH MATCH » de WH2) ; sons du combat WHP inchangés (écritures YM2610, niveau audio non nul).

**Écarts connus** : musique de sélection WH2 non portée (celle du PLAYER SELECT WHP continue).

## 6. Combat Deathmatch

Les détails ci-dessous décrivent le build de référence à sept banques P2. Le kit compact regroupe Exploding Spike et Jungle dans la banque 4 et déplace les banques de décors suivantes vers les sélecteurs 5 et 6. [Table des sélecteurs et validation](PATCHER_VALIDATION.md#backbit-platinum-mvs).

Les banques 2 à 7 accueillent les huit stages et le code de combat Deathmatch. Réactions de WH2 aux explosions (flamme) et à l'éclair (électrocution) : la P1 fixe la classe et les pointeurs de scripts des états libres 0xC8-0xCB, 0xCE-0xCF (explosions, éclair) et 0xB3/0xB7 (scie, pointes) de chaque personnage. Les projections de la scie et des pointes sont placées dans la fin libre de la zone de l'arbitre (0x2FAA20). Elle relie aussi la commande de script 0xF8 au son WH2 (0x2F88F4) et adapte l'objet d'étincelles 0x3DF8C. Scripts en tête de zone de données (0x2FB000) : flamme dans les banques 4 et 5, éclair dans la banque 7. Images 0xDFA8-0xDFFC. Décors : base du pool d'emplacements des objets WHP portée de 72 à 82 en DM (B2_INIT), effet de la cage branché sur le répartiteur d'effets de WHP (entrée 0x1C de 0x17268 → B2_CAGE → 0xEFA2), objets de WH2 (piliers, chaînes, objets des pièges) positionnés pendant le VBL par un sprite relais (`fg.s`, cases de palettes DM 24+ de la seconde moitié, RAM 0x10EB40), écritures VRAM du VBL suspendues quand la boucle principale écrit en VRAM (`vrbusy`). Le mode utilise la barre de vie unique, la minuterie à 200 et le compte de l'arbitre. Le relevé en combat, les pièges, la fin de round et l'IA sont détaillés dans [DEATHMATCH_COMBAT.md](DEATHMATCH_COMBAT.md). Les écarts encore à traiter figurent dans [SUITE.md](SUITE.md).
