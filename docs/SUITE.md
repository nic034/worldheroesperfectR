# Suite du portage

Le titre, le MODE SELECT et ses sons sont intégrés. Le combat dispose des huit stages, des pièges, de la perspective du sol, de la barre de vie unique, du compte de l'arbitre, du relevé, de l'intro et du bonus. Les mesures et les essais précédents sont consignés dans [DEATHMATCH_COMBAT.md](DEATHMATCH_COMBAT.md).

## Validation depuis un checkout propre

Le [README](../README.md#construire-sous-linux-ou-wsl) liste les entrées de construction. La chaîne archives d'origine → captures MAME → construction → 21 scénarios est automatisée et vérifiée (`prepare_inputs.py`, `prepare_captures.sh`, `rebuild.sh`, `test_modes.py --all`).

Le banc `tools/mame/test_modes.py` vérifie les transitions du sélecteur et les résultats en RAM. Avec `--stages`, il couvre le chargement, la banque, l’initialisation du défilement et le premier décompte pour les huit stages Deathmatch. Avec `--traps`, il relève les collisions des cinq stages qui infligent des dégâts et vérifie la réaction et le transfert de vie. Les essais sur le set de référence restent à effectuer sous MAME. En combat, comparer à WH2 le rendu et le placement des pièges, le compte et le relevé, et le temps écoulé. Relever le comportement de l'IA sur plusieurs personnages, y compris ceux propres à WHP.

## Écarts gameplay relevés

- L'IA borne les déplacements d'errance. La riposte pendant l'étourdissement et l'appui ponctuel sur D dépendent de modes propres à l'IA de WH2. Il reste à identifier les équivalents dans l'IA à motifs de WHP.
- Saut vers le coin pendant le compte : le code de WH2 (0x1FCA8) est repris tel quel et enchaîne les sauts tant que le joueur debout n'est pas au coin (mesuré : deux sauts de 0x7880 à 0xCC00, comme les deux sauts de WH2 sur une distance comparable). Reste à comparer à l'écran la pose finale : WH2 passe alors à l'état 0x12 (0x23C56), WHP R laisse le personnage dans son état de réception.
- Musique : les stages DM de WH2 n'utilisent que quatre pistes (`fc 28`, `fc 1D`, `fc 50`, `fc 16`), de 21 000 à 31 000 écritures YM2610 utiles chacune sur 160 s. Le pilote Z80 de WH2 n'a que 10 % d'octets communs avec celui de WHP ; la piste retenue est le rejeu des écritures enregistrées, détail et points ouverts dans [DEATHMATCH_COMBAT.md](DEATHMATCH_COMBAT.md#étude-de-la-musique-wh2-des-stages-dm-2411--faisable-rien-de-porté). Les effets SSG utilisent le volume WHP.
