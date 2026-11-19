# World Heroes Perfect R

Hack de **World Heroes Perfect** (Neo Geo, ADK 1995) : ajout du **mode Deathmatch de World Heroes 2**, porté fidèlement à partir du code et des graphismes de WH2, et écran titre « World Heroes Perfect **R** ».

> Ce dépôt ne contient **aucune ROM ni aucune donnée extraite des ROM**. Il contient le code 68000 ajouté, les outils d'analyse et de construction, et la documentation. Il faut ses propres dumps de WHP, WH2 et du BIOS pour construire l'image.

## État (19/11/2026)

| Élément | État |
|---|---|
| Écran titre « World Heroes Perfect R » (R rouge sous le TM) | ✅ fait, testé MAME (AES + UniBIOS 4.0) |
| Écran MODE SELECT de WH2 (NORMAL GAME / DEATH MATCH) | ✅ fonctionnel : 1 joueur, 2 joueurs, désaccord → tirage au sort, temps écoulé, joueur qui rejoint pendant l'écran |
| Trame de fond « WORLD HEROES PERFECT » sur le MODE SELECT | ✅ fait |
| Sons de WH2 du MODE SELECT (voix « DEATH MATCH », effets) | ✅ portés : commandes WH2 jouées depuis les tables WH2 (pilote Z80 étendu), 136 échantillons WH2 ajoutés en V4. Écarts : musique WH2 non portée, effets SSG au volume WHP |
| 8 stages deathmatch (pièges, décors, bandeau) | ⏳ à faire |
| IA deathmatch de l'ordinateur (1 joueur) | ⏳ à faire |
| Prototype v1 « murs piégés » (hors WH2, historique) | archivé dans `src/prototype/` |

## Principe technique

WHP est construit sur **le même moteur que WH2** (mêmes routines d'objets, même base RAM a6 = 0x108000, mêmes variables). Le code d'origine de WH2 est donc **exécuté tel quel dans WHP** :

- **P-ROM étendue** : P1 d'origine (2 Mo) + **P2 banquée** (registre 0x2FFFF0). Banque 1 = zone haute de WH2 (0x200000-0x2FFFFF) à ses adresses d'origine, plus le code bas de WH2 nécessaire, relogé (0x40000-0x4FFFF → +0x200000 ; 0x8000-0x1FFFF → +0x248000).
- **Crochet** en 0x00FFC8 (après le PLAYER SELECT de WHP) vers un stub logé dans un bloc d'affichage debug mort (0x4D76C) : banque 1 → état d'entrée WH2 → MODE SELECT WH2 → sortie → banque 0.
- **Changement de contexte** : la RAM touchée par l'écran WH2 (~1,1 Ko, mesurée sous MAME) est sauvegardée en 0x105000 puis rendue à WHP ; l'état vivant de WHP est conservé (joueurs en jeu $3408, langue $3006, minuterie $422C).
- **Résultat** : `0x105F00` = 0 NORMAL GAME / 1 DEATH MATCH ; `0x105F01` = choix par joueur.
- **Tuiles WH2** dans la C-ROM à +0x2000000 ; 61 points d'écriture de tuiles du moteur WH2 passent par des trampolines (bit 18 du numéro de tuile).
- **R du titre** : 2 sprites (378-379) écrits à chaque image de la boucle titre (crochet 0x1AE24), tuiles 0x18000-0x18005 (C-ROM 0xC00000).

Détails : [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Contraintes cartouche

- **P** : P1 + P2 banquée.
- **C** : > 32 Mo de sprites adressables (tuiles WH2 à +0x2000000) ; tuiles du R dans la moitié haute libre de c3/c4.
- **M1** : 256 Ko (au lieu de 128 Ko) — extension du pilote + tables WH2 dans la banque 8.
- **V** : +2 Mo (`dm-v4`, à 0x600000) pour les échantillons WH2 absents de WHP.

## Construire (environnement actuel)

Prérequis : `mame` (0.264 testé), `binutils-m68k-linux-gnu`, Python 3 + `capstone` + `Pillow`.

1. `tools/analyse/mkset.py` : remet les sets ROM aux noms MAME (attention : dans les dumps utilisés, les moitiés de 2 Mo de 090-c1/c2 sont inversées par rapport à MAME).
2. Captures MAME de WH2 (`tools/mame/w6.lua` : RAM + palettes à l'entrée du MODE SELECT, `w11.lua` : VRAM).
3. `tools/build/gen_env.py` puis `tools/build/rebuild.sh` (assemble `src/z80/ext.asm` → M1/V4 via `build_snd.py`, assemble `src/asm/*.s`, construit la banque 1, produit P1/P2 et le set `whpdm`). Prérequis supplémentaire : `z80asm`.
4. Art : `tools/art/pattern_perfect.py`, `tools/art/r_titre.py`.
5. Lancer : `mame aes -bios unibios40 -cart whpdm -hashpath hash -rompath <roms>`.

⚠️ Les scripts contiennent encore des chemins absolus de l'environnement de travail (`/home/claude/...`) : à paramétrer.

## Tests de non-régression (MAME, pilotés en Lua)

`tools/mame/drive.lua` + scénarios : `a2.lua` (1 joueur, choix DEATH MATCH), `a13.lua` (2 joueurs en désaccord → tirage au sort), `vt1.lua` (temps écoulé), `vt2.lua` (joueur 2 qui rejoint pendant l'écran → retour au PLAYER SELECT, comme WH2), `t26.lua` (R du titre).
