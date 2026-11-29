# World Heroes Perfect R

Hack de **World Heroes Perfect** (Neo Geo, ADK 1995) : ajout du **mode Deathmatch de World Heroes 2**, porté fidèlement à partir du code et des graphismes de WH2, et écran titre « World Heroes Perfect **R** ».

> Ce dépôt ne contient **aucune ROM ni aucune donnée extraite des ROM**. Il contient le code 68000 ajouté, les outils d'analyse et de construction, et la documentation. La construction utilise des dumps et des captures préparés localement. Le BIOS est nécessaire pour lancer le set sous MAME.

## Qualification de la révision fusionnée (29/11/2026)

Voir [le relevé de validation](docs/VALIDATION_2026-11-29.md) : les entrées originales et les captures sont disponibles localement, le scénario NORMAL sur WHP d'origine passe. Les branches `validation-finale` et `essai-sol` sont intégrées. **Build complet réussi et 38/38 scénarios MAME 0.276 réussis.** Voir le [rapport du build](docs/BUILD_2026-11-29.md) pour les empreintes et les limites raster restantes. La validation visuelle exhaustive et sur cartouche reste ouverte.

Après préparation de `work` et installation des dépendances, le lanceur unique effectue le contrôle des entrées, la compilation, les 38 tests MAME et génère le XML avec empreintes :

```sh
bash tools/build/qualify.sh work qualification-20261129
```

Utiliser un dossier de sortie neuf. `candidate/whpdm.zip` est un candidat tant que `STATUS` n'indique pas PASS. Le fichier `whpdm-raster.json` généré avec le ZIP doit rester à côté de celui-ci pour les essais de décor; son SHA-256 empêche de mélanger les symboles de deux builds. Les détails et captures de décor sont conservés sous `logs/mame-tests`. Aucun binaire ou patch issu des ROM n'est ajouté au dépôt. `dist/neogeo.xml` correspond au build qualifié du 29/11 (audit MAME réussi).

## Dernière ROM : correctifs et titre animé (29/11/2026)

[Rapport du build](docs/BUGFIX_TITLE_2026-11-29.md) : reset P2 et position du chiffre 1 corrigés; R de 16 × 38 pixels avec reflet blanc. Le XML de distribution correspond au ZIP compilé. Audit MAME, six scénarios ciblés et reset passent sur le nouveau build; le candidat gameplay précédent passe les 38 scénarios. Les anomalies du public, du clignotement et des bulles de victoire restent en diagnostic.

## Correctifs visuels et nouveau R (29/11, lot 2)

Voir [le rapport de qualification graphique](docs/BUGFIX_VISUAL_2026-11-29.md). Reset à chaud et position du « 10 » corrigés; R réduit avec reflet blanc. Build et XML régénérés. Banc fine LSPC/collisions et banc multi-match solo ajoutés. Les 38 scénarios passent sur le build avant modification du R; audit ROM, six essais ciblés, titre et reset passent sur le build livré. Public du ring, clignotements intra-image, hitboxes réelles et texte de victoire restent à qualifier.

## Recompilation de distribution (29/11)

[Rapport de recompilation](docs/REBUILD_2026-11-29.md) : build complet réussi, audit MAME positif, NORMAL et DEATHMATCH rejoués avec succès. Les 24 composants sont identiques à la version titre animée précédente. L'extension raster expérimentale qui échoue sur deux décors est exclue. Le XML de distribution demeure valide. ZIP compilé disponible localement, pas encore téléversé dans le dépôt privé.

## Liseré du titre et diagnostic raster (29/11, lot 4)

[Rapport du lot](docs/BUGFIX_CONTOUR_RASTER_2026-11-29.md) : liseré gris/blanc complet (122 pixels), ROM recompilée, XML audité. Seules deux C-ROM changent. Le correctif expérimental de deux retours sûrs VRAM n'est pas intégré à la version stable car le maximum d'écart du sol du ring augmente dans un scénario. Les clignotements des scies et le clipping du ring restent à résoudre.

## Nouveau logo intégral (29/11/2026)

[Rapport AES/MVS et reboots](docs/FULL_TITLE_AES_MVS_2026-11-29.md) : visuel approuvé, palette dédiée, scintillement, nettoyage des sprites à la sortie du titre. Audit ROM positif, quatre démarrages NORMAL/DEATHMATCH, six régressions et quatre resets à chaud validés. L'ancien petit R est remplacé. Pour reconstruire, placer l'image approuvée fournie avec le lot sources dans `assets/approved_title.png` ou définir `WHPR_TITLE_PNG` avant `prepare_captures.sh`. Les anciens rapports sont historiques. Le ZIP ROM et le PNG source sont des livrables locaux, non téléversés dans GitHub.

## Branches consolidées (29/11/2026)

[Rapport de fusion](docs/MERGE_BRANCHES_2026-11-29.md) : les 19 combattants, la projection de Gokuu corrigée et le tirage Deathmatch sont intégrés par défaut. La construction complète a donné 24 composants identiques au candidat roster testé, audit MAME positif. Le correctif raster expérimental est intégré en option `WHPR_RASTER_SAFE_RETURNS=1` (désactivé par défaut en raison du pic de clipping connu). Les limites du roster et du raster restent ouvertes, voir rapports associés.

## État du portage

| Élément | État |
|---|---|
| Écran titre « World Heroes Perfect R » (nouveau logo intégral) | ✅ fait, testé MAME (AES + UniBIOS 4.0) |
| Écran MODE SELECT de WH2 (NORMAL GAME / DEATH MATCH) | ✅ fonctionnel : 1 joueur, 2 joueurs, désaccord → tirage au sort, temps écoulé, joueur qui rejoint pendant l'écran |
| Trame de fond « WORLD HEROES PERFECT » sur le MODE SELECT | ✅ fait |
| Sons de WH2 du MODE SELECT (voix « DEATH MATCH », effets) | ✅ portés : commandes WH2 jouées depuis les tables WH2 (pilote Z80 étendu), 136 échantillons WH2 ajoutés en V4. Effets SSG du MODE SELECT joués avec les séquences de WH2 (27/11). Écart : musique WH2 du MODE SELECT non portée |
| 8 stages deathmatch | Décors, palettes, pièges et défilement du sol intégrés ; réactions des victimes de WH2 pour les quatre pièges (scie, pointes, explosions, éclair) : images, trajectoire et sons de WH2, identiques image par image |
| Règles et fin de combat | Barre unique, minuterie à 200, compte de l'arbitre, relevé, résultats et bonus intégrés |
| Musique des combats deathmatch | ✅ les quatre pistes de WH2, rejouées par le pilote Z80 étendu à partir d'écritures YM2610 relevées sous MAME ; 100 % des notes à moins de 6 ms de WH2 (combat de 102 s par piste) |
| IA deathmatch (1 joueur) | Déplacements d'errance bornés et déplacement vers le coin intégrés. Riposte pendant l'étourdissement et bouton D des modes d'IA de WH2 : hors périmètre (décision du 25/11) |
| Prototype v1 « murs piégés » (hors WH2, historique) | archivé dans `src/prototype/` |

## Principe technique

WHP est construit sur **le même moteur que WH2** (mêmes routines d'objets, même base RAM a6 = 0x108000, mêmes variables). Le code d'origine de WH2 est donc **exécuté tel quel dans WHP** :

- **P-ROM étendue** : P1 d'origine (2 Mo) + **P2 banquée** (registre 0x2FFFF0). Banque 1 = zone haute de WH2 (0x200000-0x2FFFFF) à ses adresses d'origine, plus le code bas de WH2 nécessaire, relogé (0x40000-0x4FFFF → +0x200000 ; 0x8000-0x1FFFF → +0x248000).
- **Crochet** en 0x00FFC8 (après le PLAYER SELECT de WHP) vers un stub logé dans un bloc d'affichage debug mort (0x4D76C) : banque 1 → état d'entrée WH2 → MODE SELECT WH2 → sortie → banque 0.
- **Changement de contexte** : la RAM touchée par l'écran WH2 (~1,1 Ko, mesurée sous MAME) est sauvegardée en 0x105000 puis rendue à WHP ; l'état vivant de WHP est conservé (joueurs en jeu $3408, langue $3006, minuterie $422C).
- **Résultat** : `0x105F00` = 0 NORMAL GAME / 1 DEATH MATCH ; `0x105F01` = choix par joueur.
- **Tuiles WH2** dans la C-ROM à +0x2000000 ; 61 points d'écriture de tuiles du moteur WH2 passent par des trampolines (bit 18 du numéro de tuile).
- **R du titre** : 1 sprite (378) écrit à chaque image de la boucle titre (crochet 0x1AE24), tuiles 0x18000-0x18005 (C-ROM 0xC00000).

Détails : [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Contraintes cartouche

- **P** : P1 de 2 Mio + P2 de 7 Mio (banque 1 pour le sélecteur, banques 2 à 7 pour les stages).
- **C** : > 32 Mo de sprites adressables (tuiles WH2 à +0x2000000) ; tuiles du R dans `dm-c9`/`dm-c10` (4 Ko chacune, à 0xC00000, dans le trou de 4 Mo entre c3/c4 et c5/c6). C-ROM WH2 élaguées : 13 568 tuiles gardées sur 98 304 (`tools/build/dm/wh2_tuiles.txt`), `wh2-c1/c2` 512 Ko, `wh2-c3/c4` 1 Mo, `wh2-c5/c6` 2 Mo.
- **M1** : 256 Ko (au lieu de 128 Ko) — extension du pilote + tables WH2 dans la banque 8.
- **V** : +2 Mo (`dm-v4`, à 0x600000) pour les échantillons WH2 absents de WHP.

## Construire sous Linux ou WSL

Installer GNU binutils pour m68k (`binutils-m68k-linux-gnu`), `z80asm`, Python 3.9 ou ultérieur et Capstone (`python3 -m pip install capstone`). MAME (0.264 utilisé dans les essais du projet) sert à la capture et au lancement. Pillow sert aux outils dans `tools/art/`.

### Chaîne complète depuis les trois archives d'origine (vérifiée le 24/11/2026)

```sh
python3 tools/build/prepare_inputs.py /chemin/wh2.zip /chemin/whp.zip /chemin/neogeo.zip work
bash tools/build/prepare_captures.sh work          # MAME : MODE SELECT de WH2, logo de WHP, tuiles C, musique DM
bash tools/build/rebuild.sh work build
python3 tools/mame/test_modes.py --all --rompath "build;work"
```

`prepare_captures.sh` lance MAME six fois (≈ 2 min) : `tools/mame/w6.lua` relève RAM, palettes et VRAM à l'entrée du
MODE SELECT de WH2 ; `tools/mame/logo_capture.lua` rend le logo de WHP au titre (image 2680) et dans la démo (image 2960)
avec des palettes codées, puis `tools/art/logo_inputs.py` en tire `logo_can.json` et `logo_iso.png`, entrées de
`tools/art/pattern_perfect.py` (trame du MODE SELECT) et `tools/art/r_titre.py` (R du titre) ; `tools/mame/wh2_music.lua`
relève pendant 300 s chacune des quatre pistes Deathmatch de WH2 (`work/music/`, rejouées par l'extension Z80). Si MAME ne trouve pas
les listes logicielles `wh2`/`whp`, donner leur dossier par `WHPR_HASHPATH`.

Contrôle : sur deux dossiers vierges, deux passages donnent un `whpdm.zip` de contenu identique, et les 21 scénarios
passent (vérification du 24/11, avant la musique ; la musique ajoute 3 scénarios, 24 au total). Les 8 entrées C produites sont identiques octet pour octet aux fichiers de référence du projet, `logo_can.json`
et `logo_iso.png` aussi. Seule la banque 1 de `dm-p2` diffère du ZIP construit avec les captures historiques : 97
octets de RAM WH2 (0x10E202-0x10E206, 0x10E900+) relevés à un autre instant. L'écran MODE SELECT reste identique
image par image (21 instantanés comparés).

Le répertoire de travail contient alors :

| Chemin sous `work/` | Entrée |
|---|---|
| `whp.zip`, `wh2.zip`, `neogeo.zip`, `aes.zip` | Sets MAME normalisés (`prepare_inputs.py`) |
| `wh2/057-*.rom` | Dumps WH2 |
| `wh2_ms_ram.bin`, `wh2_ms_pal.bin`, `wh2_ms_vram.bin` | Captures du MODE SELECT (`prepare_captures.sh`, `tools/mame/w6.lua`) |
| `c/wh2-c1.c1` à `c/wh2-c6.c6`, `c/dm-c9.c9`, `c/dm-c10.c10` | Tuiles C générées (`prepare_captures.sh`) |

Si nécessaire, `tools/analyse/mkset.py` prépare les ZIP MAME à partir de l'arborescence historique des dumps (moitiés de 2 Mio de `090-c1.rom` et `090-c2.rom` inversées). Un fichier historique `work/env_vram.bin` est accepté et prend la priorité sur `wh2_ms_vram.bin`. `tools/mame/w11.lua` reste disponible pour relever les écritures VRAM en texte.

```sh
bash tools/build/rebuild.sh --check
bash tools/build/rebuild.sh
```

On peut passer deux chemins, par exemple `bash tools/build/rebuild.sh "/mes fichiers/whpr" "/mes fichiers/roms"`. Par défaut, le résultat est `build/whpdm.zip`. Le script vérifie les entrées, assemble le code et contrôle les noms, les tailles et les CRC du ZIP avant de le publier. Un échec laisse le ZIP précédent disponible.

Pour lancer le mod sur AES, placer dans `work/` le set `aes.zip` contenant `uni-bios_4_0.rom` et `000-lo.lo`. `mkset.py` le prépare à partir des deux dumps locaux si le ZIP est absent.

```sh
mame aes -bios unibios40 -cart whpdm -hashpath hash -rompath 'build;work'
```

### Patchs IPS et liste MAME avec empreintes

`tools/build/mkips.py` fabrique, à partir de **son propre** jeu WHP d'origine et du `whpdm.zip` construit, un patch IPS
par fichier qui diffère (les fichiers nouveaux se patchent sur un fichier vide de 0 octet), un manifeste, un
`LISEZMOI.txt` et la liste logicielle MAME avec CRC32 et SHA-1 :

```sh
python3 tools/build/mkips.py creer whp.zip build/whpdm.zip ips/          # patchs + manifeste + neogeo.xml
python3 tools/build/mkips.py appliquer whp.zip ips/ whpdm.zip            # reconstruit et vérifie whpdm.zip
python3 tools/build/mkips.py xml build/whpdm.zip neogeo.xml              # liste MAME seule
```

**Les patchs contiennent des données de WHP et de WH2** (banques P2, graphismes et sons de WH2) : ils servent à
l'usage personnel de qui possède les ROM, et ne sont pas publiés ici. Vérifié le 27/11 : patchs appliqués par PyIPS
et par `appliquer`, résultat identique octet pour octet ; construction reproductible (deux constructions identiques).

`dist/neogeo.xml` est la liste MAME avec empreintes de la révision actuelle (MAME : « romset neogeo:whpdm is good »).
La placer dans un dossier à part, sans remplacer celle de MAME :

```sh
mame aes -bios unibios40 -cart whpdm -hashpath dist -rompath 'build;work'
```

À regénérer (`mkips.py xml`) à chaque changement du code ; `hash/neogeo.xml`, sans empreintes, sert aux tests.

## Tests de non-régression (MAME, pilotés en Lua)

```sh
python3 tools/mame/test_modes.py
```

Le banc lance cinq sessions AES indépendantes avec `whpdm` et UniBIOS 4.0. Il vérifie le mode NORMAL, le mode DEATH MATCH, la validation à deux joueurs, l'expiration de la minuterie et le retour au choix des personnages quand le joueur 2 rejoint. Le scénario deux joueurs accepte les deux résultats de la roulette. Le banc vérifie le résultat en RAM, tandis que le déroulement visuel de la roulette reste à contrôler à l'écran.

Le répertoire `build/mame-tests/` contient un journal par scénario. La commande retourne un code non nul en cas d'assertion en échec, d'arrêt de MAME, de délai dépassé ou de résultat Lua absent. Les options `--rompath 'dossier1;dossier2'`, `--case join` et `--mame /chemin/vers/mame` permettent de cibler un essai. Les scripts historiques restent utilisables avec `tools/mame/drive.lua`, dont `t26.lua` pour le R du titre.

Pour vérifier les huit stages Deathmatch :

```sh
python3 tools/mame/test_modes.py --stages
```

Chaque essai force l'identifiant WHP par le point d'essai déjà utilisé par `stg.lua`. Le banc confirme le stage choisi, les deux écritures du registre de banque, le numéro de banque recopié dans `DMACT`, l'initialisation du défilement ligne à ligne et le passage de la minuterie de 200 à 199. `--case stage_1c` cible un seul stage.

Pour les collisions, la suite dédiée couvre les cinq stages dont les pièges infligent des dégâts :

```sh
python3 tools/mame/test_modes.py --traps
```

Le scénario dirige le joueur vers les bords et observe les contacts sans déclencher le coup via le point d'essai RAM. Chaque journal indique le joueur touché, l'attaque `0x990–0x993` et les valeurs de vie avant et après. Le banc contrôle le code de réaction et vérifie les dégâts attendus selon l'état du combat. Il exige au moins un transfert hors K.-O. sur chacune des cinq arènes. `--case trap_16` cible la scie de l'usine. Le banc des décors (`--background`, avec le fichier `whpdm-raster.json` de la même compilation) couvre l'interruption ligne à ligne, les emplacements de sprites des objets et le défilement de la cage ; la comparaison image par image avec WH2 se fait avec `tools/analyse/bgcompare.py`.

### Tirage au sort à deux joueurs (`--toss`)

```sh
python3 tools/mame/test_modes.py --toss
```

`tools/mame/toss.lua` repère l'entrée du MODE SELECT (écriture de 0x10E204 depuis 0x24220A) et place les entrées à partir de cette image. J1 choisit DEATH MATCH et J2 valide NORMAL GAME avec quatre décalages (0, 7, 13, 29 images). Dans le cinquième cas, les deux choisissent DEATH MATCH. Le banc vérifie les choix effectivement lus par le jeu, le mode validé à la sortie et le démarrage du combat à deux joueurs avec la banque attendue. `--toss` et `--all` exigent les deux issues parmi les quatre essais en désaccord. Chaque cas écrit un CSV image par image (empreintes FIX, sprites, palettes, `$4131`, `$4555`).

Comparaison du déroulé avec WH2 d'origine (mêmes entrées, AES) :

```sh
GAME=wh2 CASE=toss D=0 OUT=wh2.csv DRIVE_SCRIPT=tools/mame/toss.lua \
  mame aes -bios unibios40 -cart wh2 -rompath work -noreadconfig -video none -sound none \
  -nothrottle -autoboot_script tools/mame/drive.lua
python3 tools/mame/test_modes.py --case toss_d0
python3 tools/analyse/tosscmp.py wh2.csv build/mame-tests/toss_d0.csv
```

`tosscmp.py` compare la suite d'états et les instants de changement jusqu'à la sortie du sélecteur. Il rejette un CSV incomplet. Utiliser les mêmes délais de validation du J2 dans les deux relevés. Si nécessaire, fournir à MAME le `-hashpath` de sa liste logicielle officielle pour l'essai WH2.

### Premier round NORMAL au temps écoulé

```sh
python3 tools/mame/test_modes.py --case normal_match
```

Le banc lance un round NORMAL à deux joueurs par les commandes AES. Il observe un impact de J1 sur J2, le passage de la minuterie de 99 à 98 puis à zéro et le résultat en faveur de J1, sans écrire dans la RAM du jeu.

### Régression complète et inventaire audio

```sh
python3 tools/mame/test_modes.py --all
python3 tools/analyse/sound_commands.py work/wh2.zip --music-only
```

`--all` sélectionne 38 scénarios (5 sélecteur, 1 round NORMAL, 8 stages, 5 pièges, 3 séries, 3 musique, 8 décors, 5 tirage). Les mesures Lua couvrent les transitions et les états en RAM. Le contrôle visuel reste à faire sur le build à qualifier. Le second outil recense les entrées 0x40 ignorées par l'extension Z80 pour les commandes préfixées par `snd68`, dans les deux tables WH2. La musique DM est rejouée à partir de relevés (voir `docs/DEATHMATCH_COMBAT.md`).

Sous MAME 0.276, les cinq scénarios ont été rejoués sur WH2 d'origine avec les deux issues du tirage, et le round NORMAL de référence sur WHP d'origine a donné la victoire à J1 au temps écoulé. Les 38 scénarios passent sur le build WHP R du 29/11; voir le rapport de build.

### Préparer les archives originales directement (sans mkset.py)

```sh
python3 tools/build/prepare_inputs.py "/chemin/wh2.zip" "/chemin/whp.zip" "/chemin/neogeo.zip" work
```

Le dossier de sortie doit être nouveau. Le programme vérifie taille et CRC des ROMs, normalise les noms, inverse les moitiés C1/C2 WHP si nécessaire et réduit C3–C6 uniquement si les deux moitiés sont identiques. Il produit les sets originaux MAME WH2/WHP, les sets BIOS MVS/AES et les dumps WH2 requis par le constructeur. Le manifeste SHA1/CRC est local. Il ne crée ni données MODE SELECT ni graphismes de remplacement.

Essai sur les trois archives fournies le 24/11/2026 : 11 ROMs WH2, 14 ROMs WHP et 5 composants BIOS uniques acceptés. UniBIOS 4.0 confirmé par CRC32 A7AAB458 et SHA1 938a0bda7d9a357240718c2cec319878d36b8f72. Renormalisation des deux sets identique ; rejet d'une moitié C3 modifiée et d'un dossier de sortie déjà existant vérifiés. Les commandes MAME et les assembleurs restent indisponibles dans le banc de cette session ; aucune validation dynamique revendiquée.


## Qualification visuelle — lot 3

[Résultats du banc approfondi et limites](docs/QUALIFICATION_VISUELLE_LOT3.md) : dernier build stable 38/38, diagnostic des listes actives LSPC, des objets attaquants, du public et du raster; variante expérimentale rejetée, aucun changement moteur sur main.
