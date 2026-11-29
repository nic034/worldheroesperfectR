# Essai expérimental de la table VRAM (29/11/2026)

Ne pas fusionner en l'état : l'écart maximal du sol du ring augmente, même si sa fréquence diminue.

Modification limitée à rtab de b2code.s : les deux RTS à 0xFA06 et 0xFA14 sont exclus de la plage VRAM occupée 0xEAD0–0xFB00. Le désassemblage WHP et rsmap.py confirment que ces deux PC terminent la routine, hors écriture VRAM critique. Le premier essai ajoutant les tests à B2_RSLOW n'est pas repris. Ici pas d'augmentation de la copie RAM (190/192 octets), marge code commun 162 octets et marge .b2x 26 octets. Les tests observés ne prouvent pas que toutes les situations sur cartouche sont sûres.

ZIP candidat : 19 645 159 octets, SHA-256 2ed7e3fd1377c154c84c4574abefde873895e019b1d67a27a99c50d8aaefca93. Seul dm-p2.p2 diffère du build stable au R entièrement cerclé. MAME 0.276 : romset neogeo:whpdm is good.

## Comparaison des sauts en solo (style 1, 1200 images actives)

| Stage | Build | Échantillons | IRQ sautées | Écarts >2 px | Max px | Images >8 px |
|---|---|---:|---:|---:|---:|---:|
| 16 | stable | 42451 | 466 | 371 | 55 | 34 |
| 16 | candidat | 42297 | 346 | 236 | 55 | 14 |
| 1b | stable | 41235 | 491 | 289 | 45 | 18 |
| 1b | candidat | 41423 | 221 | 148 | 85 | 10 |

Les états de combat divergent après changement de timing : ce ne sont pas des comparaisons à positions strictement identiques. Aucun écart A6 observé dans les relevés. Le saut de J1 est périodique toutes les 71 images actives. Les mesures indiquent une réduction du nombre d'IRQ sautées, pas une disparition confirmée du défaut visuel.

## Contrôles

rsck : scies 1394 reprises VRAM, 0 corruption, 196/39683 lignes >2 px, max 51 px, 6 images >8 px; ring 1278 reprises, 0 corruption, 109/37749 lignes >2 px, max 50 px, 4 images >8 px. Les écarts en haut de l'image restent mesurables (39 et 88 sur 896, max 67/90 px). Total 2672 reprises, zéro corruption observée.

12/12 tests ciblés : huit décors, stage_16, stage_1b, trap_16 et normal_match. La campagne complète de 38 scénarios n'est pas rejouée sur ce candidat. Clipping du ring, disparition du décor des scies pendant le saut, et validation sur matériel restent ouverts. Le fichier XML de cette branche correspond au candidat expérimental seulement. Le main conserve la ROM stable.

Pour reproduire : tools/mame/raster_detail.lua avec WHPR_FINE_SCRIPT=chemin absolu fine_visual.lua, STYLE=1, N=1200, DEEP=0 et S=16 ou 1b. Pour rsck.lua, GAME=whp C=0 SIDE=L N=1000 DBG=1, depuis la racine du dépôt. La référence du ring provient de la même instrumentation et du même moteur stable; la retouche du R n'affecte que les deux tuiles de titre. Les scripts d'orchestration et journaux sont dans WHPR_banc_raster_lot4.zip (livrable local).
