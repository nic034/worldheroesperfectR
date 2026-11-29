# Qualification graphique — lot 3 (29/11/2026)

## Build conservé

ROM stable (lot 2, avec R animé, reset et compteur corrigés) : SHA-256 `1c881d8c90ca06ba8f690761459abc6cc87256e013d8dc857634b41336ef7566`, 19 645 143 octets. 24 composants, CRC ZIP et comparaison CRC/SHA-1 avec la softlist OK. XML SHA-256 `51a4d2c8ddb760a2a4168afa8858217a52b9e87a78812f3458c16252d70273b4`. Campagne MAME 0.276 complète : **38/38 PASS**, deux issues du tirage observées. Aucun changement moteur dans ce lot stable.

## Public du ring (0x1B)

667 images échantillonnées pour chacun des jeux; 1250 tuiles distinctes observées sur WHP R. Toutes leurs données C sont identiques octet par octet à WH2 original. WH2 référence : stage imposé par une ROM de test, checksum P1 différent attendu. 1237 tuiles communes, 13 propres à l'échantillon WHP R; 1254 combinaisons communes (tuile, flip, couleurs), hors numéros de palettes. Le test exclut une tuile élaguée dans cet échantillon; il ne valide pas entièrement le placement, la cadence ou les palettes pendant l'affichage.

## Listes actives LSPC

`beam_audit.lua` : 347018 lignes échantillonnées aux IRQ sur huit arènes, aucune liste invalide ou proche de saturation (95 entrées non nulles); maximum 94. Slot zéro ambigu avec le remplissage; échantillonnage partiel, pas une preuve de toutes les lignes. Estimation statique de fin d'image dans 0x1A : pic 98 et 559 lignes estimées au-delà de 96, contrairement aux listes échantillonnées. Ne pas ignorer les lignes non échantillonnées.

## Collisions

`contact_detail.lua`, stage 0x18 : 16 impacts enregistrés, 9 objets attaquants distincts des joueurs (événements, pas neuf objets uniques), zéro pointeur de source/cible invalide. Les trois coups jugés lointains proviennent de l'objet RAM 0x100E00, gestionnaire 0x0546B0, chemin WHP 0x04DCBC :

| Image | Attaque | Distance joueurs | Distance objet-cible |
|---:|---|---:|---:|
| 3069 | 05CC | 119,82 | 18,82 |
| 3138 | 05CB | 110,82 | 32,57 |
| 3213 | 05CC | 103,32 | 19,82 |

Ces cas ne démontrent pas une collision erronée. Les limites réelles des rectangles et les contacts avec objets restent à qualifier. Ne pas corriger sur un seuil de distance entre joueurs.

## Clignotements raster : défaut confirmé, correctif expérimental rejeté

`raster_detail.lua` mesure les lignes omises et l'écart X par rapport à la table à l'IRQ suivante. A6 = 0x108000 dans les échantillons. Comparaison (les trajectoires divergent entre builds, donc pas une expérience à état de jeu identique) :

| Arène | Lignes omises stable | Lignes omises candidat | Erreur maximale stable/candidat |
|---|---:|---:|---:|
| 15 | 640/41053 | 134/42082 | 30/251 px |
| 18 | 1769/42571 | 234/39914 | 68/10 px |
| 1A | 1602/41248 | 54/41328 | 71/10 px |
| 1B | 491/41235 | 71/41625 | 45/9 px |

Candidat : extension du chemin lent aux retours FA06/FA14 et aux colonnes SCB1 C39A–C477. Build compilé SHA-256 `59ac529c2b5734ae5ee7862dbae658eb987d40757b31d73fa7e16af4a82190ca`. Campagne 34/38; 2 sorties -9 (normal, two_players), et deux échecs graphiques confirmés (decor_15 : 43 défauts D, decor_16 : 18 défauts D). Contrôle rsck interrompu sur six arènes, terminé sur 1B/1C avec zéro corruption. Candidat **rejeté** : aucune fusion moteur, aucune mise à jour de ses empreintes dans dist/neogeo.xml. Réduire le coût de l'IRQ avant de retenter, conserver zéro défaut D.

## Bulle de texte

`quote_audit.lua` : 3 débuts de combat DM, 7 NORMAL mod, 8 NORMAL original, 430/550/550 captures, fins accélérées par injection de vie. Le compteur de résultats reste à zéro dans les trois cas : il n'est pas un détecteur de victoire valide. Des bulles complètes apparaissent dans les captures DM, mais le défaut intermittent signalé n'est pas reproduit de manière certaine. Aucun correctif de texte validé. Prochaine étape : instrumenter l'écriture FIX et la palette réellement utilisée, détecter la fin du texte et comparer à WHP original dans le même état.

## Exécution des sondes

Pour beam_audit.lua, raster_detail.lua, contact_detail.lua : utiliser drive.lua avec WHPR_FINE_SCRIPT pointant sur fine_visual.lua, S=15..1c, STYLE=1, N=1200, DEEP=0, OUT=<dossier neuf>, DRIVE_SCRIPT=<sonde>. Lancer MAME aes -bios unibios40 -cart whpdm avec XML exact et BIOS. Les marqueurs BEAM/RASTER/CONTACT sont des mesures, pas des verdicts automatiques. ring_tile_audit et quote_audit ont leurs propres variables décrites dans leur code. Conserver les journaux et le SHA-256 du ZIP testé.

ROM binaire non téléversée au dépôt par cette opération : le connecteur disponible n'accepte pas un fichier local comme blob; git réseau inaccessible. Les sources, sondes et empreintes sont versionnées. Ne pas confondre absence de ROM dans Git avec un échec de compilation.
