# Suite du portage

Le titre, le MODE SELECT et ses sons sont intégrés. Le combat dispose des huit stages, des pièges, de la perspective du sol, de la barre de vie unique, du compte de l'arbitre, du relevé, de l'intro et du bonus. Les mesures et les essais précédents sont consignés dans [DEATHMATCH_COMBAT.md](DEATHMATCH_COMBAT.md).

## Validation depuis un checkout propre

Le [README](../README.md#construire-sous-linux-ou-wsl) liste les entrées de construction. La chaîne archives d'origine → captures MAME → construction → 18 scénarios est automatisée et vérifiée (`prepare_inputs.py`, `prepare_captures.sh`, `rebuild.sh`, `test_modes.py --all`).

Le banc `tools/mame/test_modes.py` vérifie les transitions du sélecteur et les résultats en RAM. Avec `--stages`, il couvre le chargement, la banque, l’initialisation du défilement et le premier décompte pour les huit stages Deathmatch. Avec `--traps`, il relève les collisions des cinq stages qui infligent des dégâts et vérifie la réaction et le transfert de vie. Les essais sur le set de référence restent à effectuer sous MAME. En combat, comparer à WH2 le rendu et le placement des pièges, le compte et le relevé, et le temps écoulé. Relever le comportement de l'IA sur plusieurs personnages, y compris ceux propres à WHP.

## Écarts gameplay relevés

- L'IA borne les déplacements d'errance. La riposte pendant l'étourdissement et l'appui ponctuel sur D dépendent de modes propres à l'IA de WH2. Il reste à identifier les équivalents dans l'IA à motifs de WHP.
- Au début du compte, le joueur debout effectue un saut vers le coin neutre. Dans WH2, l'ordinateur peut enchaîner plusieurs sauts jusqu'au coin.
- En 2 joueurs, le stage suit toujours le personnage du joueur 2. WH2 sélectionne celui du joueur sans série de victoires. Le compteur WH2 correspondant est absent de WHP.
- Le séquenceur musical WH2 n'est pas porté et les effets SSG utilisent le volume WHP.
