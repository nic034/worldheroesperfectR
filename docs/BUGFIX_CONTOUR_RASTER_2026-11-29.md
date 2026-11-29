# Liseré du R et diagnostic des décors (29/11/2026)

Build de distribution : whpdm.zip, 19645097 octets, 24 composants, SHA-256 `c35f4a1c6c0aea71e5e3487f670b8b0372a8b1ebab7b3355e5dde52cca52ff27`. Seuls dm-c9 et dm-c10 diffèrent du build stable précédent; P1/P2 et les 20 autres composants sont inchangés. Construction complète et contrôle CRC réussis. Audit MAME 0.276 avec XML régénéré : romset neogeo:whpdm is good.

## Contour du R

La silhouette de 16 x 38 pixels est conservée. Le contour est recalculé après réduction: tout pixel opaque ayant au moins un voisin orthogonal transparent ou hors image est un pixel de bord. 122 pixels en gris (palette 0x4F, index 8) en phase normale, les mêmes en blanc (index 2) pendant 12 images sur 296. L'intérieur rouge/bleu et la transparence sont invariants entre les phases. L'assertion contrôle chaque pixel du bord et chaque pixel hors bord. Capture MAME du candidat ayant les mêmes tuiles: contour blanc continu, 528 images normales + 24 de reflet, zéro anomalie de phase ou de SCB. Les deux composants ont les empreintes CRC32 02d80223 et 11a6bbc4.

## Diagnostic ciblé, non intégré au moteur stable

Arènes signalées : scies 0x16 et ring 0x1B. Désassemblage WHP original de 0xF9E0–0xFA16: les RTS de 0xFA06 et 0xFA14 suivent la restauration SR (ou un branchement sans accès VRAM). L'IRQ conservatrice les classe occupés et saute une ligne. Essai: branchement depuis B2_RSLOW vers le chemin RAM court rready pour ces deux PC seulement. Compilation réussie, 140 octets de marge code commun (au lieu de 162), aucune nouvelle place RAM.

Résultats du candidat, MAME AES UniBIOS 4.0, style 1 (sauts périodiques), 1200 images actives:
- Ring référence : 41235 échantillons, 491 lignes sautées, 289 écarts >2 px, max 45 px, 18 images >8 px.
- Ring candidat : 41409 échantillons, 432 lignes sautées, 310 écarts >2 px, max 70 px, 18 images >8 px. A6 conforme sur tous les échantillons des deux.
- Scies candidat : 42477 échantillons, 694 lignes sautées, 434 écarts >2 px, max 35 px, 23 images >8 px. La session de référence de cet essai n'a atteint aucun combat (0 échantillon), donc pas de comparaison possible.
- rsck.lua (autre scénario): scies 1655 reprises VRAM, 0 corruption, 382/37851 lignes >2 px, max ligne 67 px, 14 images >8 px; ring 1272 reprises, 0 corruption, 118/37743 lignes >2 px, max 30 px, 5 images >8 px.

Le gain sur le nombre d'IRQ servies au ring n'est pas une amélioration générale du rendu. Le chemin expérimental est rejeté dans le build de distribution. Les séquences de combat divergent après modification du timing; les métriques ne sont pas une comparaison pixel à pixel à position égale. Ne pas déclarer les disparitions furtives des décors corrigées. Poursuivre l'analyse des PC 0xC39A–0xC422 (écritures SCB) et des interruptions en VBL, en vérifiant temps CPU et reprise VRAM. Les contrôles en fin d'image seuls ne suffisent pas.

## Deuxième essai : table de plages (branche expérimentale)

Le chemin lent n'est plus modifié. Deux intervalles sûrs sont exclus de rtab. Résultats sur 1200 images actives : scies 371 -> 236 écarts >2 px, 34 -> 14 images >8 px, max 55 -> 55 px; ring 289 -> 148 écarts >2 px, 18 -> 10 images >8 px, max 45 -> 85 px. 2672 reprises surveillées par rsck sans corruption; 12/12 tests MAME ciblés réussis (8 décors, 2 stages, scie, NORMAL). Voir [la branche audit/raster-safe-returns](https://github.com/nic034/worldheroesperfectR/tree/audit/raster-safe-returns) et son rapport. Le candidat n'est pas fusionné, malgré les améliorations de fréquence, à cause du maximum accru sur le ring. Le title_shine sur le build stable final a également confirmé 528 images normales, 24 de reflet, zéro incohérence et captures identiques au candidat.
