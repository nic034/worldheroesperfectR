# Sortie de banque avant la fin Death Match

## Défaut reproduit

Après la douzième victoire solo Death Match, le code WHP passe à l'état 7,
mais la banque du dernier combat reste sélectionnée. L'appel natif de fin du
personnage (`$108F4 → $20028`), puis le générique (`$108FA → $2AC98`), lisent
alors les données de cette banque. Le parcours Hanzou AES présentait des
fragments colorés au bord gauche et manquait la carte ADK. Les mêmes écrans
Normal Game étaient propres.

La première tentative a intercepté `B2_VBL` dans les cinq banques DM et
commuté la banque au premier VBL avec la série de victoires à 12. Elle rendait
les fins Hanzou AES/MVS et la carte ADK propres, avec zéro exception CPU ;
le PC interrompu au moment de la commutation était bien en ROM fixe
(`$009E58` AES, `$009EB2` MVS). Elle modifiait néanmoins le temps du VBL de
*chaque image de combat*. Sous le même MAME, le même BIOS et les mêmes entrées,
les panoramiques Jungle MVS Turbo démarrant aux images 2280 et 2360 ont
échoué : maxima de 10 et 13 pixels, contre 5 pixels et zéro image au-delà de
8 sur la ROM témoin. Cette tentative est rejetée et son code a été retiré
des sources de production.

## Correction candidate sans coût dans le VBL

Le chemin fixe `$10840` n'appelle la fin du personnage à `$108F4` que si la
série native `$10E216` atteint 12. Le `JSR $20028` de six octets y est
redirigé, sans changer de longueur, vers un auxiliaire en ROM fixe à
`$2011E`. Ce bloc est l'ancien corps de l'écran interactif de Zeus, devenu
inaccessible après la correction qui place `RTS` à son entrée `$2011C` ; la
table des fins et les branches vers l'intérieur ont été vérifiées. L'auxiliaire
teste le sélecteur `$105F02` : en banque 0/1, il appelle directement la fin
native ; en banque DM 2–6, il appelle `B2_LEAVE_DM` à `$2F9B8E`, qui masque
les interruptions, quitte la banque DM et restaure le registre d'état avant
le retour en ROM fixe. Il appelle ensuite `$20028`, puis revient à `$108FA`
pour le générique natif. L'ancien `B2_VBL` et toutes les banques P2 restent
inchangés par cette correction de fin.

Le [générateur source](../tools/build/zeus_ending_fallback.py) vérifie les
anciens octets et les pointeurs de fin avant écriture ;
[`mkp.py`](../tools/build/mkp.py) l'applique au P1. Ses six tests de contrôle
passent. Le kit MAME d'essai a l'empreinte ZIP
SHA-256 `924a3d5160a625557ecf0c7b0f46892301749e78f6a4675d8d4581ef4ea4ee6a` ;
P1 SHA-256 `3fbc5b6981b28033a9bebc6b9ff474088a67a0bf851a48d861636ad773daaa44` ;
P2 SHA-1 `d242ef038acb29d8e8612ccccdeb686529bf95e2`, identique au candidat
précédent incluant la correction de changement de banque Jungle. L'audit MAME
du romset est bon.

## Résultats MAME 0.276

- Les parcours accélérés Hanzou Death Match AES et MVS terminent 12/12 combats,
  passent en banque 0 avant le générique, montrent la carte ADK, retournent au
  titre et enregistrent zéro exception CPU. Les résultats restent des parcours
  instrumentés ; ils ne qualifient pas tous les personnages ni le matériel.
- Un point d'arrêt AES au crochet `$108F4` a relevé `A6=$108000`, sélecteur
  de banque 2, `RASOK=$FF`, état 7 et série 12. Le changement de banque
  intervient dans la même image ; l'image suivante exécute la fin en banque 0
  sur le stage `0x1F`.
- Les 13 panoramiques Jungle documentés (AES/MVS, Standard/Turbo et départs
  alternatifs) sont complets et réussis : 13 273 images mesurées, 493 972
  échantillons de sol, zéro image au-delà de 8 pixels, zéro accès VRAM repris
  incorrectement, zéro écriture hors table et zéro attribut de palette réservé
  écrit. Les maxima sont AES Standard 5/5/5/5, AES Turbo 6/5/5, MVS Standard
  5/7/5 et MVS Turbo 5/8/5 pixels. [Mesures et empreintes des captures](evidence/dm-ending-helper-jungle13-2026-12-20.json).
- Aux deux départs MVS Turbo qui échouaient avec l'essai VBL, la correction
  candidate reproduit *exactement* les mesures de décor, les mesures raster,
  les neuf empreintes de captures par parcours et le maximum de 5 pixels de
  la ROM témoin.
- Le scénario Continue à deux joueurs passe sur AES et MVS : un combat sur
  Jungle, une défaite accélérée, Continue, deux nouveaux choix et 120 images
  actives du combat suivant sur l'arène 0x19. L'auxiliaire de fin n'est appelé
  sur aucun de ces deux parcours (`0` entrée observée).
- Quatre panoramiques Turbo ciblés sur les autres banques raster passent
  4/4, avec 1 021 images mesurées chacun : arène 0x17, maximum de 7 pixels
  sur AES et 8 sur MVS ; arène 0x19, maximum de 5 pixels sur les deux profils.
  Aucun accès VRAM repris incorrectement, dépassement de 8 pixels ou écriture
  hors table n'a été relevé. [Mesures ciblées](evidence/dm-ending-helper-raster-spot-2026-12-20.json).

## Fin de Jack : état de caméra conservé après le Death Match

La première matrice de fins sur le kit auxiliaire à 22 octets a donné 36/38
réussites. Jack (ID 15) a gagné ses douze combats sur AES et MVS, puis est
passé en banque 0 sur le stage `0x1F`, sans exception CPU ; l'écran `ROUND BONUS`
est néanmoins resté figé jusqu'au délai limite sur les deux profils. Forcer
une autre arène au dernier combat n'a pas supprimé le gel. Les journaux sont
dans `work/ending_matrix/full-dm-ending-helper/`.

Les points d'arrêt à `$28A66` montrent que Jack Normal et Jack Death Match ont
les mêmes pointeurs de couche (`$10825C=$2FF14C`, `$108268=$2FF168`, et les
pointeurs du stage `0x1F` à `$108264/$108270`). En revanche, `$10820E` vaut
`0` en Normal et `$10` en Death Match. Jack appelle ensuite `$16A32` : en
Normal, son test de `$10820E` saute le dessin et atteint `$28A6E` ; en Death
Match, il entre dans `$EBE8` et ne parvient pas à la suite de la fin. Le
compte à rebours de Jack à `$28A9A` n'est jamais initialisé. Les essais qui
remettent seulement la base de sprites `$107204`, le relais de premier plan
`$10EB40` ou le drapeau Death Match `$105F00` à leur état Normal échouent.

Un essai RAM qui remet uniquement `$10820E` à zéro dès l'entrée de l'état 7,
avant l'auxiliaire de changement de banque et `$20028`, conserve cette valeur
jusqu'à `$28A66` et termine la fin. Le correctif ROM d'essai ajoute alors
`clr.w $20E(a6)` après `B2_LEAVE_DM` dans l'auxiliaire fixe : sa longueur
passe de 22 à 26 octets, dans l'ancien corps inaccessible de Zeus. La branche
Normal saute cet ajout. Son P1 a l'empreinte SHA-1
`c883ff8a8e0a0e1b09b658ebcc1339e668376731` ; son P2 reste
`d242ef038acb29d8e8612ccccdeb686529bf95e2` (SHA-1). Les parcours Jack
AES et MVS de ce kit d'essai passent chacun 12/12 combats, l'écran de fin,
le générique, Game Over et le retour au titre, avec zéro exception CPU ; l'état
7 dure 9 550 images sur les deux profils. Journaux :
`work/ending_matrix/dm-jack-camera-helper-id15/`.

La capture Jack à +480 montre la même tour et le même dialogue que Normal,
avec un décalage visible de palette ou d'animation ; les captures +8500 et
Game Over +120 sont identiques pixel par pixel. Cela ne démontre pas une
identité visuelle sur chaque image. La matrice complète Death Match sur le
nouveau kit et les contrôles généraux restent à terminer avant publication.
La validation sur NeoSD, MiSTer et cartes AES/MVS physiques reste à faire.
