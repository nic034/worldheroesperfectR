# Suite du portage — état au 19/11/2026 19:10 et marche à suivre

## Fait et testé (MAME 0.264, AES + UniBIOS 4.0)
- Titre « World Heroes Perfect R ».
- MODE SELECT de WH2 : 1J, 2J, désaccord → tirage au sort, temps écoulé (minuterie de WHP, réarmée à 0x2C0 par WH2), joueur qui rejoint pendant l'écran (retour au PLAYER SELECT comme WH2 0x188C8 ; `$3408` vivant conservé en sortie).
- Résultat du mode : `0x105F00` (0/1), `0x105F01` (choix par joueur).

## 1. Sons — fait (19/11/2026)
- Commandes son WH2 du MODE SELECT (0xE2, 0xE3, 0xEC, 0xEE) jouées depuis les tables WH2 : préfixe 0x04 côté 68000 (`src/asm/snd68.s`), extension du pilote Z80 (`src/z80/ext.asm`), M1 256 Ko, `dm-v4` (136 échantillons WH2). Détails : `docs/ARCHITECTURE.md` §5.
- Tests : `tools/mame/s2.lua`/`s3.lua` (trace ADPCM-A, l'écoute des ports doit couvrir 0x0000-0xFFFF, port = adresse & 0xFF), `s4.lua` (non-régression des sons du combat WHP).
- Restes optionnels : données SSG de WH2 (volume), musique WH2 (type 0x40, actuellement ignorée). Pour les stages, chaque nouveau son WH2 passe par le même mécanisme : il suffit que le code WH2 relogé l'envoie par 0x200A52.

## 2. Règles du deathmatch dans le combat
**Relevé complet fait : voir `docs/DEATHMATCH_COMBAT.md`** (rôle des 39 tests du moteur, couverture DM/NORMAL, différences WHP, ordre de travail).
- 41 tests du drapeau `$4131` dans le moteur WH2 (zone 0x8000-0x47FFF) : à lister avec `tools/analyse/ms_full.py` / `d68.py` et classer (choix du stage, HUD, minuterie de round `$4108 = 0x200` en 0x009E84, fin de round…).
- Dans WHP, le drapeau est `0x105F00` (et non `$4131`, qui a un autre usage potentiel dans WHP) : chaque comportement porté le lira là.

## 3. Les 8 stages
- Table id → nom WH2 0x0413E6 (ids 0x1C, 0x1A, 0x16, 0x19, 0x15, 0x12, 0x17, 0x13) ; titre 0x0413B2.
- Le combat tourne dans le moteur WHP : il faut greffer les objets pièges de WH2 (code relogeable en banque comme pour le MODE SELECT, appelé à chaque image du combat) + décors (couches de fond WH2, tuiles WH2 déjà en C-ROM +0x2000000) + palettes.
- Ordre conseillé : Spike Wall (mécanique proche du prototype v1), puis les autres, un par un, chacun validé en vidéo.

## 4. IA deathmatch (1 joueur)
- 54 tests de `$4131` dans le code par personnage de WH2 (0x210000-0x227FFF, routine commune 0x212FA6) → transposition aux tables d'IA des persos WHP.

## Limites connues
- Musique WH2 non portée ; effets SSG au volume WHP.
- Scripts avec chemins absolus de l'environnement de travail.
