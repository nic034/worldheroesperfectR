# Roster 19 et tirage des décors Deathmatch — candidat du 29/11/2026

ROM construite : whpdm.zip, 19 653 238 octets, 24 composants, 46 602 752 octets décompressés. SHA-256 : `6ee2d13d4e2198a89739ae2c5b5707c579b4e6a33e64a12a4c609ad4a5086418`. Audit MAME 0.276 : romset neogeo:whpdm is good. Carte raster : B2_RSLOW_WRITE = 0x2F9E48. Les 23 autres composants sont identiques au candidat roster précédent.

## Règle
Les IDs 17/18/19 (Zeus, NEO-DIO, Son Gokuu) sont accessibles directement dans la sélection. Zeus occupe une troisième rangée; sa miniature est produite depuis les sprites stock, 4 tuiles en fin des C-ROM de titre. Correctif ciblé de la choppe Gokuu inclus. Pour les trois nouveaux combattants, quel que soit le côté, B2_STAGE emprunte la branche PRNG native 0x1375A et masque sur 7 avant d'ajouter 0x15. Les règles de série et les décors assignés des autres personnages sont conservés, ainsi que le mécanisme d'imposition de stage pour les anciens bancs. La ROM utilise un PRNG, non une source d'aléa matériel.

## Banc sur le ZIP exact
MAME 0.276, AES japonais et MVS européen, sélection joystick, un joueur, aucun écrit RAM ou stage imposé. Deux essais par personnage et plateforme, validation du mode retardée de 0 ou 97 images; 480 images actives de combat par essai, actions directionnelles, sauts et attaques.

| Plateforme | ID | Adversaire | Stage | Banque | Retard | Changements de vie |
|---|---:|---:|---|---:|---:|---:|
| AES | 17 | 9 | 1C | 2 | 0 | 4 |
| AES | 17 | 9 | 1C | 2 | 97 | 4 |
| AES | 18 | 11 | 19 | 6 | 0 | 5 |
| AES | 18 | 11 | 19 | 6 | 97 | 5 |
| AES | 19 | 16 | 17 | 4 | 0 | 5 |
| AES | 19 | 16 | 17 | 4 | 97 | 5 |
| MVS | 17 | 12 | 1B | 6 | 0 | 5 |
| MVS | 17 | 12 | 1B | 6 | 97 | 5 |
| MVS | 18 | 6 | 18 | 5 | 0 | 5 |
| MVS | 18 | 6 | 18 | 5 | 97 | 5 |
| MVS | 19 | 12 | 17 | 4 | 0 | 6 |
| MVS | 19 | 12 | 17 | 4 | 97 | 5 |

12/12 PASS, 5760 images actives, cinq décors distincts. Aucun stage ou banque incohérent. Les deux retards donnent le même décor à conditions initiales identiques : ces essais ne démontrent pas la distribution des huit issues ni l'absence de répétitions. Un essai d'ajout du compteur d'images au PRNG ne démontre pas d'amélioration et n'est pas retenu. Restent à tester le versus deux joueurs, les huit décors pour chacun et plusieurs matchs consécutifs.

Sur le candidat roster antérieur, 12/12 démarrages AES/MVS NORMAL/DM avaient réussi. Les fins NORMAL accélérées ont atteint le résultat pour les trois personnages, mais en DM deux essais de fin au temps écoulé accélérée (Zeus, Gokuu) n'ont pas franchi la phase 2. NEO-DIO a atteint le résultat. Ces observations ne prouvent pas un blocage en partie naturelle; elles imposent une qualification supplémentaire. Pas de fusion dans main avant résolution. Les autres exploits de gameplay restent ouverts.

Rejouer avec MODE=dm TARGET=17/18/19 DELAY=0/97 OUT=<dossier neuf> DRIVE_SCRIPT=<chemin absolu tools/mame/random_stage.lua> et tools/mame/drive.lua. Utiliser le XML de cette branche, les BIOS et les ROM originales préparées. Le ZIP de ROM compilé est un livrable local, non ajouté au dépôt.
