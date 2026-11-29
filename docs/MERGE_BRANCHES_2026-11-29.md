# Fusion des branches — 29/11/2026

Fusion avec conservation de l'historique de main (935cc09), audit/roster-random (6569b64) et audit/raster-safe-returns (1ff5193). qualification-build-20261129 (76d7cac) était déjà ancêtre de main. Aucune branche supprimée, aucune réécriture d'historique.

## Configuration par défaut

19 combattants sélectionnables, portraits et navigation, correctif de la garde de la projection de Son Gokuu, tirage PRNG natif des huit arènes Deathmatch pour les nouveaux personnages, nouveau titre intégral. Le chemin raster de référence est conservé. dist/neogeo.xml et hash/neogeo.xml correspondent au build par défaut.

Reconstruction complète effectuée sur les sources fusionnées localement : 24/24 composants ROM identiques octet pour octet au candidat audit/roster-random (6569b64); XML identique; CRC ZIP OK; audit MAME 0.276 : romset neogeo:whpdm is good. SHA-256 du ZIP reconstruit : `38e26e8cd385847ca1155a676f322ebfd3dc9efea15f45295f397546e9a8f586`. Le ZIP peut différer par ses métadonnées d'archive. Les résultats précédents restent applicables aux composants identiques, mais ne constituent pas une nouvelle campagne complète.

## Variante raster intégrée, désactivée par défaut

Le correctif de la table rtab est désormais disponible dans main sous condition d'assemblage RASTER_SAFE_RETURNS. Le constructeur valide WHPR_RASTER_SAFE_RETURNS (0 ou 1, défaut 0). Pour l'activer, construire dans un dossier distinct et régénérer son XML :
```sh
WHPR_RASTER_SAFE_RETURNS=1 bash tools/build/rebuild.sh work build-raster-experimental
python3 tools/build/mkips.py xml build-raster-experimental/whpdm.zip build-raster-experimental/neogeo.xml
```
Ne pas utiliser le XML de distribution pour ce build expérimental. Les six banques Deathmatch ont été assemblées avec ce drapeau, avec 146 octets libres en code commun et 26 en .b2x. La construction expérimentale complète a été interrompue par la limite de temps avant la création du ZIP; elle n'est pas qualifiée. Voir EXPERIMENT_RASTER_SAFE_RETURNS.md pour les mesures historiques (pic du ring 45 -> 85 px). Le correctif est conservé, pas imposé au joueur.

## Limites de validation

Voir ROSTER_RANDOM_2026-11-29.md : 12/12 essais Deathmatch des trois personnages, mais deux essais antérieurs de fin accélérée (Zeus et Gokuu) non conclusifs; cinq arènes réellement tirées, pas encore les huit; test versus deux joueurs et série de matchs à compléter. Les autres exploits de gameplay, les anomalies raster et la qualification physique restent ouverts. Les 38 tests de non-régression et les reboots sur le roster fusionné restent à rejouer. La fusion est une consolidation demandée, pas une déclaration de correction exhaustive. Le PNG source externe et le ZIP ROM restent des livrables locaux.
