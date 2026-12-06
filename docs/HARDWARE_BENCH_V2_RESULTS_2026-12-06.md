# Banc matériel v2 — résultats du 6 décembre 2026

**Matrice initiale : 42 contrôles réussis sur 44 ; deux échecs du banc ont
conduit à une correction, puis quatre reprises ciblées ont réussi.** La matrice
complète de 44 contrôles n'a pas été rejouée avec cette dernière correction.
Les anciens échecs restent enregistrés et refusés par le validateur actuel.

Ces exécutions utilisent une cartouche de diagnostic originale sous
**MAME 0.276**, AES/UniBIOS 4.0 et MVS/Europe. Elles valident les détecteurs.
**Jeu WHPR reconstruit : NOT RUN. Matériel physique : NOT RUN.** Aucune
conclusion de compatibilité physique ni de correction des problèmes visuels
du jeu n'est déduite de ces contrôles.

## Preuves conservées

| Série | Exécutions | Contrôles | Observation brute |
|---|---:|---|---|
| [Matrice initiale](evidence/hardware-v2-2026-12-06/initial/report.md) | 44 | 42 PASS, 2 FAIL | 6 PASS, 30 FAIL attendus, 6 REVIEW attendus, 2 INCOMPLETE |
| [Reprise MVS après correction](evidence/hardware-v2-2026-12-06/mvs-correction/report.md) | 3 | 3 PASS | Baseline PASS ; reset et watchdog INCOMPLETE, interruption attendue entièrement détaillée |
| [Reprise baseline AES](evidence/hardware-v2-2026-12-06/aes-correction/report.md) | 1 | 1 PASS | PASS |

Les rapports JSON correspondants contiennent les profils, commandes, sessions,
compteurs, événements, empreintes des sources et fichiers d'entrée. Les traces
JSONL et journaux MAME sont copiés sans modification d'octets. Les chemins des
rapports sont normalisés ; leurs empreintes originales et celles des copies
publiées figurent dans le [manifeste](evidence/hardware-v2-2026-12-06/manifest.json).
Aucune ROM, aucun BIOS et aucune copie du répertoire d'exécution n'est publié.

Les mesures MAME après correction correspondent à la révision
[`f08be47`](https://github.com/nic034/worldheroesperfectR/commit/f08be477ec91af3701df4640fb95dfeedc80b63e).
Le [patch de correction](evidence/hardware-v2-2026-12-06/mapping-correction.patch)
permet de reconstruire les quatre fichiers de sources de la première série,
en l'appliquant à l'envers dans une copie séparée de cette révision. Les
empreintes des deux états ont été vérifiées contre les rapports. Les autres
sources du banc sont identiques entre les séries.

## Ce que les essais ont effectivement démontré

- Les neuf exceptions natives des vecteurs **3 à 11** sont détectées sur les
  deux profils. Chaque contrôle prend une exception, passe par son handler
  synthétique et reprend par `RTE`, puis continue la boucle CPU. Une reprise
  normale du programme ne masque donc plus ces exceptions.
- Une instruction illégale exécutée **avant l'armement**, à la frame 400,
  reste enregistrée dans les compteurs `startup` après la frame 500. Elle
  produit un échec d'observation sur AES comme sur MVS.
- Des lectures ordinaires des vecteurs ne produisent aucun faux événement.
  Un `TRAP #15` effectivement exécuté et récupéré ne devient pas une alerte.
- La corruption déclarée d'un mot ROM dans la fenêtre bancaire ou fixe est
  détectée, alors que le CPU continue. L'injection utilise l'API directe de
  l'émulateur uniquement sur la cartouche synthétique ; elle n'est pas
  présentée comme une écriture du CPU dans une ROM physique.
- Les accès banque alias/byte/hors plage, l'ouverture IRQ suspecte, les
  écritures vidéo byte, l'absence de recharge watchdog et les resets restent
  détectés. Une phase CPU saine précède les accès fautifs pour permettre une
  véritable comparaison de banque entre deux frames.
- Les baselines AES/MVS et les contrôles sans faute restent propres. Les
  trois exceptions potentiellement volontaires TRACE/LINE A/LINE F sont
  conservées comme `REVIEW`, conformément au contrat annoncé.

Le vecteur **2 / BUS_ERROR** est surveillé par le hook, mais **NOT EXERCISED**
par un stimulus CPU dans cette série. Ses tests de protocole ne remplacent pas
un contrôle positif réel. Les fenêtres ROM sont identifiées par sept mots
chacune et par frame ; le reste des octets et les sélections transitoires entre
deux échantillons ne sont pas qualifiés.

## Défaut découvert dans le banc pendant la matrice

Après un reset MVS, le BIOS change de slot et déclenche **25 notifications de
mapping** : 10 `rw`, 10 `r` et 5 `w`. La première version n'en gardait que
16 en détail et son contrôle attendait seulement des changements d'écriture.
Le validateur a donc refusé les deux contrôles MVS `reset` et `watchdog_gap`.

La correction conserve jusqu'à **64 détails de mapping**, avec les totaux
exacts au-delà. Les autres événements, dont les exceptions CPU, gardent leur
limite de 16 détails. Le contrôle synthétique de reset accepte uniquement
des couples raison/mode cohérents, tous postérieurs au reset observé, tous
détaillés, avec la couverture requise et sans erreur supplémentaire.

Les reprises montrent **25 événements et 25 détails** dans chacun des deux
cas. Leur observation brute reste `INCOMPLETE`. La dérogation ne concerne que
le résultat du contrôle négatif et ne permet jamais de qualifier un jeu dont
l'observation est interrompue. Relire les anciennes traces ne les transforme
pas en succès : leurs neuf détails manquants restent manquants.

## Deux autres faux succès corrigés

### Continue

Le premier combat pouvait cumuler des frames actives séparées par des
interruptions. Il exige désormais **120 frames actives consécutives**, comme
le second combat. Un contre-test alternant une frame active et une frame
inactive échoue sans déclencher la défaite accélérée.

Cette correction concerne le scénario de test. Elle ne démontre pas la
résolution des textes sombres ou du décor corrompu de
[l'issue #7](https://github.com/nic034/worldheroesperfectR/issues/7).

### Identité des entrées

Une reproduction a montré qu'un BIOS modifié pendant une exécution pouvait
laisser une observation PASS associée à son ancienne empreinte. Les entrées
sont maintenant relues et hachées avant et après chaque exécution ; une
modification invalide le résultat et bloque les essais suivants.

Le processus utilise exclusivement des copies dans un répertoire fermé.
L'ajout d'un BIOS externe plus prioritaire ne change donc pas les fichiers
exécutés. Les originaux, copies, manifeste, cibles des liens et inventaire
runtime sont contrôlés. Les tests couvrent notamment taille et date
inchangées, fichiers supprimés, copie corrompue et ajout inattendu.

## Compatibilité Windows du banc

La [première CI de cette révision](https://github.com/nic034/worldheroesperfectR/actions/runs/47644484320)
a réussi sur Linux et Windows/Python 3.9, mais a refusé à tort une archive
fraîchement générée sur **Windows/Python 3.12**. Le banc comparait les tuples
complets de `stat(path)` et `fstat(fd)`.

Dans [CPython 3.12.10](https://github.com/python/cpython/blob/v3.12.10/Modules/posixmodule.c),
le premier chemin copie la date de création dans `ctime`, alors que
[le chemin des descripteurs](https://github.com/python/cpython/blob/v3.12.10/Python/fileutils.c)
conserve la date de changement des métadonnées. Ces valeurs peuvent donc
différer sans modification pendant le hachage.

La correction compare les `stat` avant/après entre eux, et les `fstat`
avant/après lecture et après une seconde ouverture entre eux. Le premier
descripteur reste ouvert pendant la vérification. Les contrôles d'identité,
taille, dates, cible de lien et SHA-256 sont conservés. Cinq nouveaux tests
acceptent les dates Windows distinctes mais stables et refusent les véritables
changements ou remplacements. Cette adaptation de l'hôte est postérieure aux
mesures MAME référencées plus haut ; elle ne modifie aucun observateur Lua et
n'a pas entraîné une nouvelle campagne MAME.

## Validation sans ROM commerciale

**164 tests locaux passent** sur les sources finales :

| Suite | Tests |
|---|---:|
| Patcher et exports | 5 |
| Résultats des scénarios existants | 12 |
| Validateur, fixtures et orchestration matériel | 44 |
| Identité des fichiers d'entrée | 18 |
| Copie et inventaire des assets MAME | 14 |
| Sonde raster Lua | 9 |
| Observateur bus et intégration des banques Lua | 23 |
| Échantillonnage des fenêtres ROM Lua | 13 |
| Exceptions natives : protocole Lua | 16 |
| Scénario Continue Lua | 10 |

La CI conserve Windows 2022 / Ubuntu 22.04 et Python 3.9 / 3.12. Les suites
Lua s'exécutent sur Linux avec `liblua5.4`. La CI ne contient aucune ROM de jeu
commerciale et ne remplace pas les exécutions MAME consignées ci-dessus.

Le kit IPS est inchangé :

```text
SHA-256 WHPR_IPS.zip
10ba1a1cd2cbd9a8828e9b02096e96266f880727172baeed3f866658e2f944cc
```

Pour poursuivre sur le jeu, fournir le `whpdm.zip` reconstruit et son
`neogeo.xml`, ou reconstruire le kit publié avec le `WHP.zip` original.
Pour la console, utiliser la [fiche terrain](HARDWARE_FIELD_TEST.md) et
conserver chaque tentative, y compris les échecs intermittents suivis d'une
relance réussie.
