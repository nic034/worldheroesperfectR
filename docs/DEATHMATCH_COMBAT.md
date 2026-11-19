# Le deathmatch dans le combat — relevé WH2 et plan de portage (19/11/2026)

Relevé fait sur WH2 (MAME 0.264, set MVS) : lecture des 95 tests du drapeau `$4131(a6)` (0x10C131) et **comparaison de couverture de code** entre un combat DEATH MATCH et un combat NORMAL (mêmes persos Hanzou contre C. Kidd, images 1400 à 2800, trace `noloop` du 68000 → ensemble des PC exécutés).

« Rôle » = lu dans le code. « Rôle probable » = déduit du contexte, à confirmer en trace.

## Ce que fait le mode (vu en capture WH2)
- Stage = **personnage adverse + 0x10** (ids 0x10-0x1F). 16 ids pour **8 décors** distincts (2 persos par stage) — tables WH2 0xFECC (16 octets/stage), 0x9000, 0x104CC, 0x1054C, 0x1058C, 0x105CC, 0x1060C.
- Bandeau du nom du stage (ex. « SKINHEAD DEATHMATCH ») et titre « DEATH MATCH » avant le combat.
- **Minuterie 200** (mot BCD 0x200 au lieu d'un octet).
- **Barre de vie unique « tir à la corde »** : les deux jauges partagent un total, les dégâts de l'un s'ajoutent à l'autre (bornes 0xED/0xEE en 0x0359F2).
- Pièges du décor (objets du stage), murs/cordes.

## Les 39 tests du moteur (zone basse WH2)
| Adresse WH2 | Rôle |
|---|---|
| 0x009E84, 0x01D35A | minuterie de round = 0x200 en DM (deux chemins d'entrée de round) |
| 0x009FE8 | vies de départ 0x77 au lieu de 0x76, `$6026` remis à 0 |
| 0x00AD6A, 0x00ADC0 | choix du stage : adversaire + 0x10 |
| 0x00BB0E | minuterie gardée sur 16 bits (sinon `andi #$ff`) |
| 0x00BB7E | affichage de la minuterie à 3 chiffres |
| 0x00BCA8 → 0x04F8E6 | création des objets propres au DM (bandeau, pièges ; code 0x04F8E6-0x04FEA6, tests de `$3005` par stage) |
| 0x00BD32 | objet d'annonce (rôle probable : message de début de round) |
| 0x00BFEC | fin de round : chemin DM |
| 0x00C8D2 | décompte des rounds : chemin DM |
| 0x00CA5C | K.-O. quand la vie vaut 0xFF : chemin DM |
| 0x00CB10, 0x00CB58 | bonus de temps calculé sur la minuterie 3 chiffres |
| 0x013E8E, 0x02E0AA, 0x02E0BE | remise à 0 du drapeau ; 0x02E0BE le **met à 1 si le stage est entre 0x10 et 0x1F** (démo d'attraction) |
| 0x019F62 → 0x01A19A | séquence d'avant-combat DM (147 PC, la plus grosse zone propre au DM) |
| 0x01F240 | décompte `$4147` (rôle probable : délai entre deux pièges) |
| 0x023830, 0x024562, 0x024594, 0x0245D2 | joueur touché par un piège (`$4137`) → état 0x23C56 |
| 0x02C94E, 0x02D0BA, 0x02D116, 0x02D16E | dessin des jauges : barre unique du DM |
| 0x0359F2 | transfert de vie entre les deux joueurs (tir à la corde) |
| 0x03621C | bornes du terrain en DM (`$4120`, `$4104`/`$4106`) |
| 0x03647C | rôle probable : contact joueur/décor en DM |
| 0x042A8A, 0x042B38, 0x042B64, 0x042C46 | MODE SELECT (déjà porté) |
| 0x04358E | fond de l'écran VS : pas de décor par stage en DM |
| 0x04533A, 0x04534E, 0x046BB8, 0x046BCC | tuiles d'affichage remplacées en DM (0x2DFC / 0x2DF8) |

## Décisions de Nicolas (19/11)
- Fidélité maximale à WH2 pour tout le mode deathmatch.
- Personnage WHP sans stage DM dans WH2 → **stage DM tiré au hasard** parmi les 8.
- **IA : celle de WHP reste la base, avec le comportement DM de WH2 face aux pièges et aux murs** (les 56 points d'IA DM de WH2, transposés aux profils d'IA de WHP).

## Les 56 tests de l'IA (zone haute WH2 0x2108AE-0x226E32)
8 blocs **quasi identiques** (même code, mêmes 7 tests aux mêmes positions à quelques octets près, vérifié) : la logique DM de l'IA est générique, copiée dans chaque module d'IA : l'ordinateur évite les murs (`$2(a5)` comparé à 0x8000), ne déclenche pas certaines attaques, etc. À transposer aux profils d'IA de WHP.

## Couverture : code exécuté seulement en DM
1033 adresses en 76 zones. Principales : 0x01A19A-0x01A500 (avant-combat), 0x04F8E6-0x04FEA6 (objets DM), 0x01064C-0x010732 et 0x010DB2 (chargement du stage), 0x0364BE-0x036528, 0x02CAA4-0x02CB88 (jauges), et dans le moteur haut 0x208AF2-0x20B39C (couches de décor, palettes). Liste complète : `tools/analyse/pcs_dm_diff.txt` (régénérable par `tools/mame/wtr.lua` + `tools/analyse/pcset.py`).

Limite : un seul combat, un seul stage (0x1A). Les pièges qui n'ont pas été déclenchés n'apparaissent pas ; il faudra une trace par stage.

## Pourquoi ce n'est pas une simple copie dans WHP
1. **Les variables du combat ont bougé dans WHP.** Le moteur d'objets est commun, mais pas les globales du combat : la minuterie WHP est `$4109` (octet, chargé depuis `$3414`), pas `$4108` ; `$4131` sert à autre chose dans WHP (valeurs 0/1/2) ; les tests de `$410A` passent de 33 à 7. Chaque comportement doit être retrouvé dans la routine WHP équivalente.
2. **Les stages de WHP ont un autre format** : ids masqués sur 5 bits (0x00-0x1F ; ids libres à vérifier), descripteurs de 32 octets, 3 entrées par stage dans la table 0x17774 (rôle probable : couches ; descripteurs en 0x164D6), contre 6 bits / 16 octets dans WH2. Les 8 décors WH2 doivent être convertis, et il faut un moyen d'ajouter des ids sans casser les existants.
3. **Pas de place dans la P1 fixe** : moins de 15 Ko libres, en petits morceaux (le plus grand fait 0x3FC). Pendant le combat, la fenêtre 0x200000 doit rester sur la banque 0 (code des persos WHP). Le code DM ira donc dans la **banque 2** (libre dans `dm-p2`), appelé par de courts tremplins en P1 fixe : passage en banque 2, appel, retour en banque 0, interruptions masquées pendant l'appel (l'IRQ VBlank reste mémorisée et part au retour). Condition à vérifier avant d'écrire le premier tremplin : le code DM ne doit appeler que des routines WHP de la zone fixe.

## Constats complémentaires (19/11, soir)
- **Ids de stage libres dans WHP** : les entrées 0x15-0x1F de la table des stages WHP (0x164D6, 32 octets) pointent toutes sur la couche du stage 0 avec une seule couche → inutilisées comme stages de combat. 0x1F sert de valeur temporaire dans de nombreux écrans ; **0x15-0x1C** (8 ids) peuvent recevoir les 8 décors DM. À confirmer : aucune lecture de ces ids ailleurs.
- **Même format de couche de décor** dans les deux jeux (5 pointeurs + 1 mot, 24 octets : WHP 0x2F7800, WH2 0x2C8180-0x2C82B8). La conversion des décors WH2 est donc une copie avec relogement de pointeurs, pas une réécriture.
- **Données P-ROM lues seulement en DM** (écoute des lectures 0x000000-0x2FFFFF par blocs de 256 octets, même combat) : environ 25 blocs (~6 Ko) dans la zone haute WH2 pour le stage 0x1A (décor 0x2DCB00-0x2DD1FF, 0x2CD600-0x2CD9FF, 0x2EEE00-0x2EF1FF ; images d'objets 0x282D00-0x2AC7FF). Les graphismes eux-mêmes sont en C-ROM (déjà présents à +0x2000000). Ordre de grandeur pour 8 stages + code : quelques dizaines de Ko.
- **Interruptions WHP** (vecteurs 0x9018, 0x901E, 0x92E4) : 18 routines, aucun appel vers 0x200000-0x2FFFFF, aucun saut indirect (seulement la BIOS 0xC00438/0xC0044A).

## Où loger le code et les données DM pendant le combat
Le moteur WHP lit pendant tout le combat les données de la fenêtre 0x200000 (images des persos, décor). Deux solutions fidèles au matériel :
1. **Banque 2 = copie de la zone haute WHP dans laquelle les données des décors WHP sont remplacées par les décors et le code DM.** En combat DM, aucun décor WHP n'est affiché : on sélectionne la banque 2 pour tout le combat, la banque 0 partout ailleurs. Code et données des persos sont identiques dans les deux banques. Prérequis : délimiter exactement les données de décor WHP (format de couche connu, à suivre jusqu'au bout) et vérifier qu'elles ne servent qu'au décor affiché.
2. Tremplins vers la banque 2 depuis la P1 fixe (interruptions masquées pendant l'appel) : ne marche que pour du code qui ne lit aucune donnée de la banque 0 ; les images d'objets DM, lues par l'afficheur de sprites WHP, resteraient inaccessibles. Solution de repli.

Choix retenu : **1**, sous réserve du prérequis.

## Mesure de la place (19/11, 20h)
Méthode : jeux de test où la table des stages est forcée (WHP 0x110BE, 4×16 octets : le stage WHP dépend du rang du combat et d'un tirage 0-3, pas de l'adversaire ; WH2 0xAD72 `addi.b #$10,d4` → `move.b #stage,d4`), écoute des lectures de la zone 0x200000-0x2FFFFF pendant ~850 images de combat, par blocs de 256 octets (`tools/mame/wpst.lua`, `w2st.lua`). Les 8 stages DM de WH2 tournent tous ainsi (capture vérifiée).
- **WHP** : les données de décor occupent un seul bloc continu, **0x2F7800-0x2FFFFF (34 Ko)**, découpé stage par stage dans l'ordre ; aucun de ses blocs n'est lu par tous les stages (seulement les blocs de frontière entre deux stages voisins). → Libérable dans la banque 2 pendant un combat DM.
- **WH2, 8 stages DM** : ~154 blocs propres à un seul stage (≤ 38 Ko, majorant : granularité de 256 octets et bruit dû aux actions différentes des persos d'un combat à l'autre) + ~22 blocs communs au DM, + le code DM (zone basse WH2, ~20 Ko lus, avec bruit).
- **Bilan provisoire : le besoin (≈ 40-50 Ko) dépasse les 34 Ko libérés.** Il faut soit des tailles exactes (en suivant les structures de décor, au lieu des blocs de 256 octets), soit libérer d'autres données WHP inutiles en combat DM (rôle probable : animations de fond propres aux stages WHP, repérées en 0x2C1700, 0x275500… mais pas encore prouvées).

## Ordre de travail
1. Délimiter les données de décor WHP dans la zone haute ; construire la banque 2 (copie + emplacement libéré) ; bascule banque 2 au début d'un combat DM, banque 0 à la fin ; test de non-régression sur tous les persos.
2. Règles sans décor : minuterie 200, vies 0x77, barre « tir à la corde », bonus de temps, fin de round. Testable sur un stage WHP existant.
3. Ids de stage DM + conversion du décor **Skinhead** (0x1A, celui de la capture) → premier stage complet avec pièges, en vidéo.
4. Les 7 autres stages, une trace de couverture par stage.
5. Avant-combat (titre DEATH MATCH, bandeau), écran VS.
6. Attribution des stages : table WH2 pour les persos communs, tirage au hasard pour les autres.
7. IA : greffe de la logique DM générique de WH2 (évitement des pièges/murs) dans l'IA WHP de **chaque** perso, y compris ceux absents de WH2 (décision de Nicolas : adapter). **Uniquement en DEATH MATCH** (test de 0x105F00, comme WH2 teste $4131) : IA NORMAL de WHP inchangée. Variables d'état de l'IA (`$6045`…) à retrouver dans l'IA WHP.

Estimation honnête : les étapes 1-2 représentent une session, puis environ une session par stage. Le nombre de stages restants (8) fait de cette phase la plus longue du projet.
