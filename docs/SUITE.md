# Suite du portage

Le titre, le MODE SELECT et ses sons sont intégrés. Place réduite le 27/11 (archive 24,2 → 19,8 Mo, voir [DEATHMATCH_COMBAT.md](DEATHMATCH_COMBAT.md#place-2711)). Le combat dispose des huit stages, des pièges, de la perspective du sol, de la barre de vie unique, du compte de l'arbitre, du relevé, de l'intro, du bonus et de la musique de WH2. Les mesures et les essais précédents sont consignés dans [DEATHMATCH_COMBAT.md](DEATHMATCH_COMBAT.md).

## Derniers retours utilisateur

[Correctifs et résultats](BUGFIX_TITLE_2026-11-29.md) : reset, compte de dix secondes, titre animé. Le public du ring, le clignotement en combat et la validation de toutes les bulles de victoire restent ouverts.

## Qualification du main fusionné (29/11)

[Build complet et résultats](BUILD_2026-11-29.md) : 38/38 scénarios MAME 0.276, audit ROM positif, 10 191 écritures B2_RSLOW et zéro corruption sur 10 363 reprises VRAM surveillées. La perspective reste perfectible : 2 414 lignes en écart de plus de 2 px sur 307 919, avec un maximum de 105 px en haut de l'image (stage 0x18). Priorités : comparer avant/après et WH2 aux mêmes positions, mesurer la charge raster et A6, tester visuellement puis sur cartouche. La softlist de distribution est actualisée.

## Validation depuis un checkout propre

Le [README](../README.md#construire-sous-linux-ou-wsl) liste les entrées de construction. Le banc `test_modes.py --all` compte 38 scénarios, dont cinq pour le tirage au sort et un pour un premier round NORMAL à deux joueurs jusqu'à son résultat. Ces nouveaux essais ont été étalonnés sur WH2 et WHP d'origine sous MAME 0.276. Leur exécution sur WHP R nécessite le `whpdm.zip` compilé de la révision à qualifier.

Le banc `tools/mame/test_modes.py` vérifie les transitions du sélecteur et les résultats en RAM. Avec `--stages`, il couvre le chargement, la banque, l’initialisation du défilement et le premier décompte pour les huit stages Deathmatch. Avec `--traps`, il relève les collisions des cinq stages qui infligent des dégâts et vérifie la réaction et le transfert de vie. Avec `--background`, il contrôle les décors des huit stages (voir [DEATHMATCH_COMBAT.md](DEATHMATCH_COMBAT.md#banc-des-décors-et-corrections-2611)). Les essais sur le set de référence restent à effectuer sous MAME. En combat, comparer à WH2 le rendu et le placement des pièges, le compte et le relevé, et le temps écoulé. Comportement de l'IA près des murs et des pièges relevé le 27/11 sur 130 combats (`tools/mame/aiwall.lua`, voir DEATHMATCH_COMBAT.md).

## Écarts gameplay relevés

- L'IA borne les déplacements d'errance (seuils de WH2). La riposte pendant l'étourdissement et l'appui sur D (niveaux d'ordinateur 2 à 4) sont relevés précisément (voir [DEATHMATCH_COMBAT.md](DEATHMATCH_COMBAT.md#relevé--riposte-et-bouton-d-de-lia-dm-de-wh2-2511)). Ils ne concernent ni les murs ni les pièges, et WHP n'a pas les modes d'IA correspondants : **hors périmètre** (décision de Nicolas du 25/11 : l'IA de WHP reste la base, seule la logique DM face aux murs et aux pièges est reprise).
- Saut vers le coin pendant le compte : le code de WH2 (0x1FCA8) est repris tel quel et enchaîne les sauts tant que le joueur debout n'est pas au coin (mesuré : deux sauts de 0x7880 à 0xCC00, comme les deux sauts de WH2 sur une distance comparable). La pose d'arrivée de WH2 (état 0x12) est portée le 26/11 pour 13 personnages. Elle se termine correctement au relevé comme à la fin du compte (vérifié).
- Pièges, comparaison visuelle à WH2 (25/11, revue le 26/11) : la scie et les pointes avaient le bon enchaînement mais pas la trajectoire de WH2 (victime 30 % plus haut). Leurs projections de WH2 sont portées le 26/11. Les banques 3 et 6 sont presque pleines (472 et 64 octets libres). Les explosions projetaient la victime avec la brûlure de WHP, 3 fois plus loin ; **la réaction « flamme » de WH2 est désormais portée**. Elle reprend les images, la trajectoire et le rebond de WH2, identiques image par image sur la hauteur et les phases (voir [DEATHMATCH_COMBAT.md](DEATHMATCH_COMBAT.md)). L'éclair (WH2 0x19 / WHP R 0x1A) est comparé et sa réaction de WH2 (électrocution, squelette, étincelles) portée le 26/11. Les écarts de position relevés (recul ralenti, hauteur décalée d'une image, atterrissage plus bas) viennent du défilement de la caméra, pas du portage.
- Musique : les quatre pistes DM de WH2 sont rejouées (écritures YM2610 relevées sous MAME, 100 % des notes à moins de 6 ms de WH2 sur 102 s par piste). Balayage du 26/11 : aucun effet joué en combat DM ne prend un canal de la musique. Seul le son WH2 0x4F le ferait, et il n'est jamais envoyé. La commande F2 n'est envoyée qu'au départ par crédit en mode MVS, jamais sur AES (vérifié). Le partage n'a donc pas de cas réel sur la cible (voir [DEATHMATCH_COMBAT.md](DEATHMATCH_COMBAT.md#musique-wh2-des-stages-dm--portée-2511)). Les effets SSG du MODE SELECT jouent les séquences de WH2 (registres SSG identiques à WH2, vérifié le 27/11). Son de la scie mesuré identique à WH2 (canal, niveau, rythme, échantillon) ; gardé tel quel (décision du 26/11).
- Rendu (28/11) : le décalage d'une image du haut du décor (jusqu'à 142 px) et une corruption VRAM rare de l'interruption du sol sont corrigés. Reste : lignes du sol sautées quand WHP écrit en VRAM pendant le bas de l'image (0 à 50 images sur 900 selon le stage), voir [DEATHMATCH_COMBAT.md](DEATHMATCH_COMBAT.md). Message de tirage du MODE SELECT identique à WH2 (police et cadre).

## Place pour le code Deathmatch

Le code commun des banques DM dispose de 372 octets libres (zone 0x2F8800-0x2F9FFF) et de 78 octets dans la seconde zone `.b2x` (0x2F8400-0x2F85FF), après le déplacement du son WH2 le 27/11. Si cela ne suffit plus, étendre la commutation de banques est possible mais coûteux :

- État au 28/11 : code commun .b2 plein à 62 octets près, .b2x à 18 octets.
- Ajouter des banques ne donne pas plus de place visible en même temps : la fenêtre P2 (0x200000-0x2FFFFF) montre une banque de 1 Mo à la fois, et chaque banque DM doit garder la copie de la banque haute de WHP, appelée en permanence.
- Une banque « de code » avec des sauts relais (changer de banque, appeler, revenir) devrait recopier aussi tout ce que ce code lit dans la banque du stage, et tenir compte du VBL et de l'interruption ligne à ligne, qui peuvent tomber pendant l'appel.
- La P1 fixe (1 Mo) est occupée par WHP ; ses suites d'octets nuls sont des tables de données, aucune n'est prouvée libre.

Étape suivante possible avant cela : les cases de palettes 55-60 de DMPAL (192 octets par moitié), libres mais chargées comme palettes 0xF7-0xFC ; vérifier d'abord qu'aucun objet DM n'emploie ces palettes.
