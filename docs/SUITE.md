# Suite du portage

Le titre, le MODE SELECT et ses sons sont intégrés. Le combat dispose des huit stages, des pièges, de la perspective du sol, de la barre de vie unique, du compte de l'arbitre, du relevé, de l'intro, du bonus et de la musique de WH2. Les mesures et les essais précédents sont consignés dans [DEATHMATCH_COMBAT.md](DEATHMATCH_COMBAT.md).

## Validation depuis un checkout propre

Le [README](../README.md#construire-sous-linux-ou-wsl) liste les entrées de construction. La chaîne archives d'origine → captures MAME → construction → 24 scénarios est automatisée et vérifiée (`prepare_inputs.py`, `prepare_captures.sh`, `rebuild.sh`, `test_modes.py --all`).

Le banc `tools/mame/test_modes.py` vérifie les transitions du sélecteur et les résultats en RAM. Avec `--stages`, il couvre le chargement, la banque, l’initialisation du défilement et le premier décompte pour les huit stages Deathmatch. Avec `--traps`, il relève les collisions des cinq stages qui infligent des dégâts et vérifie la réaction et le transfert de vie. Les essais sur le set de référence restent à effectuer sous MAME. En combat, comparer à WH2 le rendu et le placement des pièges, le compte et le relevé, et le temps écoulé. Relever le comportement de l'IA sur plusieurs personnages, y compris ceux propres à WHP.

## Écarts gameplay relevés

- L'IA borne les déplacements d'errance (seuils de WH2). La riposte pendant l'étourdissement et l'appui sur D (niveaux d'ordinateur 2 à 4) sont relevés précisément (voir [DEATHMATCH_COMBAT.md](DEATHMATCH_COMBAT.md#relevé--riposte-et-bouton-d-de-lia-dm-de-wh2-2511)). Ils ne concernent ni les murs ni les pièges, et WHP n'a pas les modes d'IA correspondants : **hors périmètre** (décision de Nicolas du 25/11 : l'IA de WHP reste la base, seule la logique DM face aux murs et aux pièges est reprise).
- Saut vers le coin pendant le compte : le code de WH2 (0x1FCA8) est repris tel quel et enchaîne les sauts tant que le joueur debout n'est pas au coin (mesuré : deux sauts de 0x7880 à 0xCC00, comme les deux sauts de WH2 sur une distance comparable). Reste à comparer à l'écran la pose finale : WH2 passe alors à l'état 0x12 (0x23C56), WHP R laisse le personnage dans son état de réception.
- Musique : les quatre pistes DM de WH2 sont rejouées (écritures YM2610 relevées sous MAME, 100 % des notes à moins de 6 ms de WH2 sur 102 s par piste). Reste à observer un effet de WHP qui prend un canal de la musique en combat réel (l'arbitrage n'est vérifié que par un test forcé) et à écarter le risque de la commande F2 (voir [DEATHMATCH_COMBAT.md](DEATHMATCH_COMBAT.md#musique-wh2-des-stages-dm--portée-2511)). Les effets SSG utilisent le volume WHP.
