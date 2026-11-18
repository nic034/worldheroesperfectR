# Suite du portage — état au 19/11/2026 00:35 et marche à suivre

## Fait et testé (MAME 0.264, AES + UniBIOS 4.0)
- Titre « World Heroes Perfect R ».
- MODE SELECT de WH2 : 1J, 2J, désaccord → tirage au sort, temps écoulé (minuterie de WHP, réarmée à 0x2C0 par WH2), joueur qui rejoint pendant l'écran (retour au PLAYER SELECT comme WH2 0x188C8 ; `$3408` vivant conservé en sortie).
- Résultat du mode : `0x105F00` (0/1), `0x105F01` (choix par joueur).

## 1. Sons (prochaine étape)
Constats :
- Même pilote Z80 ADK : WH2 v8.5 (NMI 0x0C53), WHP v8.8.7 (NMI 0x0D70, file de commandes 0x0DF0).
- Les deux M1 (128 Ko) sont **pleines** : la fusion impose une M1 agrandie (fenêtres banquées du Z80, ports 0x08-0x0B ; 8 bits × 16 Ko), donc une M1 plus grosse sur la cartouche et dans la softlist (`audiocpu`).
- Les V-ROM WHP font 6 Mo ; les échantillons WH2 (4 Mo) iront à partir de 0x600000.
- Le MODE SELECT envoie 0xE2, 0xE3, 0xEC, 0xEE (via WH2 0xAA26). `tools/mame/snd1.lua` envoie des commandes brutes au Z80 et enregistre (`-wavwrite`) ; il faut le faire pendant un passage **silencieux** pour comparer WH2/WHP (le premier essai était pollué par la musique d'attract).
Marche à suivre :
1. Désassembler la boucle principale du pilote WHP à partir de 0x0DF0 (z80dasm), trouver la table de commandes (pointeurs de séquences) et le format des entrées ADPCM-A (adresses début/fin en V-ROM).
2. Même chose côté WH2, extraire les séquences + échantillons de chaque commande utilisée par le deathmatch.
3. Ajouter ces commandes à des numéros libres du pilote WHP (données dans la zone M1 étendue), échantillons à +0x600000 ; table de correspondance numéro WH2 → numéro WHP appliquée dans la copie relogée de WH2 0xAA26.

## 2. Règles du deathmatch dans le combat
- 41 tests du drapeau `$4131` dans le moteur WH2 (zone 0x8000-0x47FFF) : à lister avec `tools/analyse/ms_full.py` / `d68.py` et classer (choix du stage, HUD, minuterie de round `$4108 = 0x200` en 0x009E84, fin de round…).
- Dans WHP, le drapeau est `0x105F00` (et non `$4131`, qui a un autre usage potentiel dans WHP) : chaque comportement porté le lira là.

## 3. Les 8 stages
- Table id → nom WH2 0x0413E6 (ids 0x1C, 0x1A, 0x16, 0x19, 0x15, 0x12, 0x17, 0x13) ; titre 0x0413B2.
- Le combat tourne dans le moteur WHP : il faut greffer les objets pièges de WH2 (code relogeable en banque comme pour le MODE SELECT, appelé à chaque image du combat) + décors (couches de fond WH2, tuiles WH2 déjà en C-ROM +0x2000000) + palettes.
- Ordre conseillé : Spike Wall (mécanique proche du prototype v1), puis les autres, un par un, chacun validé en vidéo.

## 4. IA deathmatch (1 joueur)
- 54 tests de `$4131` dans le code par personnage de WH2 (0x210000-0x227FFF, routine commune 0x212FA6) → transposition aux tables d'IA des persos WHP.

## Limites connues
- Pendant le MODE SELECT, les numéros de sons WH2 jouent des sons WHP.
- Scripts avec chemins absolus de l'environnement de travail.
