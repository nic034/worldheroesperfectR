# Corrections et qualification graphique — 29/11/2026 (lot 2)

Build avant le changement du R : SHA-256 49fdfefa29baf0bd7a9b86954b04e35c25bfebfd940a994770ee1afd75e7cc8a.
Build livré avec le nouveau R : SHA-256 1c881d8c90ca06ba8f690761459abc6cc87256e013d8dc857634b41336ef7566.
24 composants; ZIP 19645143 octets. Audit CRC/SHA-1 MAME 0.276 positif. Les binaires restent hors Git.

## Corrections effectives
- Reset à chaud : la banque P2 reste sélectionnée après le reset BIOS. Le crochet de démarrage 0xD8DE appelle 0x91E0 (trou borné et vérifié), masque les IRQ, efface les flags DM, sélectionne la banque 0, réinitialise LSPC_MODE. Depuis le ring (banque 6), 22 captures de la séquence de difficulté sont identiques au démarrage à froid; revalidé avec le nouveau R.
- Décompte : dernière entrée digpos 0x8C009000 -> 0x90008C00, axes Y/X conformes à WH2 pour le « 1 » de « 10 ». Recompilé.
- Titre : silhouette R 19x45 -> 16x38, 1 sprite au lieu de 2; variantes 3+3 tuiles, sans changer la palette ni le modulo LSPC. Cycle logiciel de 296 images, reflet 12 images (0,203 s à 59,185 Hz), déphasé de 104 images. En PAL 50 Hz la période est ~5,92 s. Deux apparitions dans le test MAME, 528 images normales + 24 de reflet, zéro anomalie détectée; le titre disparaît entre ces deux apparitions, la période entière n'a pas été observée sur un titre continu. Sections assemblées .c5 et .c6 : 58 octets chacune.

## Banc MAME
- Build précédent avec correctifs reset/compteur : 38/38 scénarios; deux issues du tirage constatées.
- Build avec R : audit ROM, NORMAL, DEATHMATCH, normal_match, stage_1b, decor_1b, trap_18 (6/6), test titre et 22 captures reset. Comparaison octet par octet des deux ZIP décompressés : seuls 090-p1.p1 (103 octets, blocs titre), dm-c9 et dm-c10 changent. La campagne complète de 38 scénarios n'a pas été répétée sur le nouveau R.
- Instrumentation fine en solo sur le build précédent (fine_visual.lua, DEEP=1; 8 arènes, 2 styles supplémentaires en 18/1b; 1200 images actives par essai; aucune injection de vies/positions pendant le combat, stage initial imposé).
  - 12 000 images actives, 11 débuts de combat, 166 diminutions de vie dont 15 associées à un piège, 87 entrées en proximité (heuristique).
  - 10 817 164 écritures VRAM observées, 17 379 changements de décor hors SCB4 raster intentionnel, 4 734 changements candidats pendant la zone visible du sprite.
  - Maximum 94 sprites par ligne estimée à la fin de l'image (limite 96), zéro dépassement estimé, zéro chute massive du nombre de sprites du décor. Les listes réelles par scanline et le timing des ports LSPC sur cartouche ne sont pas prouvés par ces instantanés.
  - Trois coups distants >100 px dans l'arène 18 (attaques 05CB/05CC) à vérifier au niveau de l'objet attaquant et des hitboxes. La distance entre centres des joueurs ne suffit pas à établir une collision erronée, notamment pour les projectiles. Aucune correction de collision arbitraire.
- Banc multi-match solo (solo_visual.lua) : accélération des fins optionnelle, captures des chiffres, résultats et textes. Premier lot : 16 combats, 12 résultats, 18 086 images actives, aucune disparition massive détectée. Les fins accélérées ne constituent pas une validation du gameplay intégral sans injection.

## Points encore ouverts
Public du ring : pas de tuile manquante identifiée lors du relevé des C-ROM; comparaison fine de l'animation et des positions avec WH2 à poursuivre. Clignotements : absence de disparition massive à la fin d'image n'exclut pas un défaut intra-image; candidats VRAM à examiner, limites de timing réelles à mesurer. Texte de victoire : captures prolongées effectuées, aucune correction du texte confirmée. Les hitboxes réelles et les collisions de projectiles restent à qualifier. Ne pas déclarer ces bugs résolus sur la seule base des tests ci-dessus.

## Reproduire le banc fine
Depuis la racine du dépôt, avec un build et ses BIOS disponibles, créer un dossier de sortie neuf par scénario :
```sh
mkdir -p build/fine-1b
S=1b STYLE=0 N=1200 DEEP=1 OUT="$PWD/build/fine-1b" \
DRIVE_SCRIPT="$PWD/tools/mame/fine_visual.lua" \
mame aes -bios unibios40 -cart whpdm -hashpath hash -rompath 'build;work' \
  -noreadconfig -noautosave -skip_gameinfo -video none -sound none -nothrottle \
  -autoboot_script "$PWD/tools/mame/drive.lua"
```
Relancer avec S=15,16,17,18,19,1a,1b,1c et STYLE=1 pour 18/1b. Vérifier le marqueur FINE, la couverture effective et les CSV/TSV; les signaux MID_VISIBLE sont des candidats et non un verdict de corruption. Le contrôle titre utilise title_shine.lua, OUT=<dossier>, sans injection de RAM.
