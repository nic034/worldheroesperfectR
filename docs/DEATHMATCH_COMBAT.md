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

## Mesure à l'octet et choix du banking (19/11, 20h30)
Mesure par octet (`tools/mame/w2b.lua`, joueur qui traverse tout le décor, référence = combat NORMAL `w2bn.lua`) :
- Données propres à chaque stage DM (zone haute WH2) : **3,5 à 4,5 Ko par stage** (31 Ko lus pour les 8), en 3 morceaux par stage : emplacement de 0x640 octets (zone 0x2CC1EC-0x2D3EEC), emplacement de 0x780 octets (zone 0x2DB46C-0x2E60EC), données de couche (0x2ED800-0x2F0E00) + quelques images d'objets (0x284000-0x2B3000). En comptant les emplacements entiers : ≤ 4,5 Ko par stage.
- Commun aux 8 stages DM : ~1,4 Ko lus (images 0x2A3452-0x2AC705) + 1,5 Ko partagé entre quelques stages.
- **Palettes DM : zone basse WH2 0x7000-0x7FFF** (index 0x300, 0x80 palettes, 7 stages) et 0x6000-0x6FFF (index 0x280, stage 0x16). Le chargeur de WHP lit les palettes en ROM fixe 0x1000 + index×32 (zone 0x1000-0x8FFF, pleine) : en DM, les palettes seront lues dans la banque du combat (crochet sur le chargeur).
- Code DM (zone basse WH2) : ~10-15 Ko à estimer exactement.

Total ≈ 55 Ko : trop pour les 34 Ko libérés dans une seule banque. **Solution retenue : plusieurs banques DM.**
- Banque 0 : WHP d'origine. Banque 1 : MODE SELECT (WH2).
- **Banques 2 à 5 : chacune = copie de la zone haute WHP où 0x2F7800-0x2FFFFF reçoit le code DM + 2 stages DM** (≈ 4 + 2×4,5 + 3 + 12 ≈ 28 Ko ≤ 34 Ko).
- Un combat DM sélectionne la banque de son stage au chargement du stage, la banque 0 est rétablie à la fin du combat.
- Matériel : registre de banque 0x2FFFF0 sur 3 bits (MAME : 8 banques au plus), P2 = 5 Mo. **La carte PROG/flashcart visée doit gérer le banking standard au-delà de 2 Mo de P2** (à vérifier pour la carte réelle).
- Espace « inutilisé » dans les ROM WHP : < 15 Ko en zone basse et ~29 Ko en zone haute, en petites suites de zéros situées dans des tables de données, sans preuve qu'elles soient libres → non utilisé.

## Fait : bascule de banque du combat DM (19/11, 21h)
- Crochet `src/asm/stg.s` (bloc debug mort 0x4D5D2) sur l'appel 0x1711E → 0x16B6A (initialisation de stage, appelée par 20 écrans). Si `0x105F00` = 1 **et** que l'appelant est le combat (adresse de retour 0x10028) → banque 2 ; dans tous les autres cas → banque 0.
- Banque 2 provisoire = copie exacte de la zone haute WHP (`tools/build/mkp.py`, remplacée par `bank2.bin` dès qu'il existe).
- Test (`tools/mame/b2.lua`) : partie DM → `BANK 0002` au chargement du stage du combat ; partie NORMAL → `BANK 0000`. Combats identiques image par image entre les deux parties (attendu tant que la banque 2 est une copie).

## Constats pour le portage du premier décor
- Le dessin des colonnes de décor est **le même code** dans les deux jeux (WH2 0x208966 = WHP 0xECCC), à un indicateur près : `$3030(a6)` global dans WH2, `$301C(a5)` par couche dans WHP. Format des données identique.
- Décor Skinhead (WH2 0x1A) : structure de couche 0x2C81C8 → données contiguës 0x2EEE24-0x2EF1E1 (séquences, table de morceaux, colonnes).
- Les deux emplacements de 0x640/0x780 octets par stage sont lus par WH2 0x209864 via une table de paires (WH2 0x1039C pour le stage 0x1A : 0x2DCAEC, 0x2CD4AC), seulement quand la caméra défile. Rôle exact à établir (couche de défilement plein écran, probablement le sol).
- Tables WHP par stage lues à l'initialisation : 0x164D6 (couches), 0x168D6 (`$300C`), 0x16916 (`$3024`/`$3020`), 0x16936 (`$3017`), 0x16976 (musique, via 0xD190), 0x16F26, 0x17774 (palettes). Les entrées 0x15-0x1F existent avec des valeurs par défaut.
- Musique : la musique de stage de WHP est choisie par stage (0x16976). La musique WH2 (type 0x40) n'est pas encore portée → à traiter pour les stages DM.

## Anatomie d'un stage DM de WH2 (Skinhead 0x1A, relevé 19/11 21h)
Mesures : VRAM du combat (`tools/mame/w2v.lua`), lecteurs des tables (`w2pc.lua`).
- **Couche 1 (colonnes)** : structure 0xFECC[stage] → 0x2C81C8, sprites 1-21, palettes 0x81-0x8E. Même format et même moteur que WHP → copiable.
- **Couche 2 (« panorama »)** : structure commune 0x10FDE (`$238` = table de paires 0x102CC + stage×8 → 0x2DCAEC [0x780 octets] et 0x2CD4AC [0x640 octets]), sprites 50-81, base de sprite 0x32. Ce sont des bandes de sprites toutes faites (mots tuile + attribut, 32 sprites de 12 ou 5 tuiles), mises à jour par WH2 0x209766-0x2099E0 (installation, défilement 0x20992A → 0x209522/0x20955C/0x209596/0x209652). **Ce mode de couche n'existe pas dans WHP** (aucune routine équivalente, recherche normalisée) : WHP ne fait que des couches en colonnes (sa 2e couche est aussi en sprite 0x32). → Ce code WH2 (~1,2 Ko) doit être porté dans la banque DM et appelé à la place de la mise à jour de la 2e couche WHP pendant un combat DM.
- **Objets du décor** : sprites 100-109, palette 0xC3.
- **Palettes** : WH2 charge pour un stage DM les palettes ROM 0x300-0x37F dans les palettes 0x80-0xFF. Le stage en utilise une partie (vus : 0x81-0x8E, 0x90, 0xA9, 0xB0, 0xB1, 0xB4, 0xBB, 0xC3, 0xF1). WHP ne réserve au décor que 0xC0-0xFF (et charge 0x60-0xBF depuis ses propres palettes générales). **Mesuré** (`tools/mame/wpal.lua`, 3 stages WHP, 50 s de combat avec coups spéciaux, attributs de sprites écrits en VRAM) : WHP utilise en combat des palettes 0x80-0xBF hors décor (0x92, 0x9C, 0x9E, 0xAB, sprites 119-249 = persos/effets). → Charger le bloc WH2 0x80-0xFF tel quel casserait des effets WHP. **Choix : renuméroter les palettes du décor DM vers 0xC0-0xFF** (zone que WHP réserve au décor) dans les données portées (colonnes, panorama, objets/pièges). Mêmes couleurs à l'écran. Condition : ≤ 64 palettes distinctes par stage DM (Skinhead : ~17 vues) → inventaire exhaustif par stage en lisant les données (pas seulement ce qui est affiché).

## Fait : premier stage DM affiché dans WHP (Skinhead, 19/11 22h)
Vidéo de travail : combat DM sur le décor Skinhead de WH2 (foule, ring, sol « 2 HEROES », bandeau), combat WHP inchangé en mode NORMAL.
- **Banque DM** (`tools/build/dm/build_dm.py` → `bank2.bin`) : copie de la zone haute WHP ; 0x2F7800-0x2FFFFF reçoit palettes DM, liste de palettes, couche en colonnes, tables du panorama, code du panorama WH2. Place restante : ~27 Ko.
- **Couche en colonnes** : format décodé (`tools/build/dm/wh2stage.py`, `tools/analyse/colparse.py`) — segments à en-tête 5 octets (type/longueur, palette, attribut bas, tuile) puis 0-3 octets par tuile selon le type ; 64 tuiles par flux ; découpage vérifié sur les 8 stages (les flux s'enchaînent exactement). Conversion : relogement des pointeurs, **palettes renumérotées** vers 0xC0+, **bit 0x40 de l'attribut** (tuiles WH2 à +0x2000000).
- **Panorama** : code WH2 0x20950C-0x2099E1 recopié tel quel dans la banque (tests de `$300F` neutralisés) ; variables `$504/$520/$524` libres dans WHP (vérifié : seulement effacées au démarrage). Branché par 6 aiguillages en ROM fixe (`src/asm/dmsw.s`, blocs debug 0x4D564/0x4D910/0x4D966) : dessin initial (0x10022), défilement vertical (0x169D6, 0x16A3E), horizontal (0x16AA2, 0x16B12), position (0x16CB0). Aiguillage = `$3005` dans [0x15, 0x1C] → code de la banque, sinon code WHP.
- **Palettes** : WHP lit ses palettes en ROM fixe 0x1000 + n×32 (n ≤ 0x3FF, tous pris). Index ≥ 0x400 redirigés vers la banque DM par 5 petites routines (`src/asm/palhelp.s`, blocs 0x4D6DE/0x4D878) branchées sur les 8 sites de lecture. Palette 0xFF (ombres WHP) = couleur de l'ombre WH2.
- Inventaire des palettes des 8 stages : 5 à 24 palettes chacun (≤ 64) → la renumérotation tient pour tous.
- Provisoire : tout combat DM est forcé sur le stage 0x15 = Skinhead (`stg.s`).

## Fait : les 8 stages DM et le choix du stage (19/11, 22h30)
- **4 banques DM (2 à 5), 2 stages par banque**, même disposition dans chacune (palettes 0x2F7800, code 0x2F8800, données 0x2F8E00) : P2 = 5 Mo (softlist mise à jour). Place libre restante par banque : 18-20 Ko.
- Ids WHP : 0x15 = WH2 0x12, 0x16 = 0x13, 0x17 = 0x15, 0x18 = 0x16, 0x19 = 0x17, 0x1A = 0x19, 0x1B = 0x1A (Skinhead), 0x1C = 0x1C. Les 8 s'affichent (image de contrôle).
- **Choix du stage** (`B2_STAGE`, appelé par le crochet de stage) : comme WH2 0xAD6A, stage = stage DM du personnage adverse. Table générée depuis WH2 (`stagetab.bin` : personnage WH2 i → structure de couche du stage 0x10+i). WHP garde l'ordre des 14 persos de WH2 (indices 0-13, vérifié sur les tables de noms) ; **Jack, Ryofu, Zeus, Neo-Dio, Gokuu (14-18) → stage aléatoire** (générateur de WHP 0x1375A, RAM seule). Personnage = `$6004` du joueur − 1 (0x106004 / 0x106104, même place que WH2).
  - 1 joueur : adversaire ordinateur (fidèle à WH2).
  - 2 joueurs : personnage du joueur sans série de victoires (WH2 0xAD92, compteur `$6069`) ; voir « Fait : séries de victoires » plus bas.
- **Objets de stage WHP** : la table WHP 0x17C0A ne garde que 4 bits du numéro de stage → nos ids retombaient sur les objets des stages WHP 5-0xC (plantage sur 2 stages). Aiguillage `sw_obj` (0x10028) : stage DM → `B2_OBJ` (vide pour l'instant ; c'est là que viendront arbitre et pièges).
- **Titre de stage WHP** en début de round (objet 0x1D33E, table de 12 stages lue hors bornes) : en DM, même minutage mais objet hors écran (`B2_TITLE`) ; le titre DM de WH2 viendra avec l'avant-combat.
- **Ombres** : palette 0xFF (ombres WHP) = noir, comme les ombres de WH2. (Correction : la palette WH2 0xC3 est celle de l'arbitre, pas des ombres.)

## Bloquant suivant : correspondance des variables du combat WH2 → WHP
L'arbitre (WH2 0x4F8E6, 8 états 0x4FB94-0x4FE82) lit `$41DA`, `$4338`, `$4137`, `$3031`, `$4148`… ; les règles DM aussi. WHP a réorganisé ces variables (ex. minuterie `$4109` au lieu de `$4108`, pas de `$6069`). Il faut une table de correspondance établie routine par routine avant de porter arbitre, pièges et règles. Les objets DM devront aussi être dessinés avec la table d'images de WH2 (0x295000) : le dessin des objets WHP (0xA0B0) lit 0x262800 ; marque prévue = routine de l'objet dans la banque DM (≥ 0x2F7800).

## Correspondance des variables et règles DM (19/11, 22h45)
- **Outil** `tools/analyse/varmap.py` : aligne les séquences d'instructions WH2/WHP en ignorant les déplacements `$xxxx(a6)`, puis vote. 240 variables appariées (148 identiques) → `docs/varmap_wh2_whp.txt`. Les variables du moteur commun gardent leur adresse dans WHP ($3004, $3409, $4102-$4106, $4120-$4122, $4130, $4140, $41DA/$41DC/$41DD, $6204, champs joueur $6004/$600C…). Exceptions repérées : WH2 `$3031` = WHP `$3016` ; WH2 `$4137` existe dans WHP avec un autre codage (1/2/3) ; `$340B`, `$413E`, `$4146`, `$4148`, `$4162`, `$41DB`, `$4338` propres à WH2.
- **Fin de round** : WH2 a trois machines à états complètes (normale 0xBFF4, **DM 0xC02E → 0xC258-0xC6xx**, démo 0xC072). WHP n'a que la normale (0x11C9C, même `$41DA`). La fin de round DM se porte donc en bloc (309 instructions, `tools/analyse/dmclos.py c02e c900 c02e c258 c4a0`), appelée à la place de celle de WHP pendant un combat DM. Appels externes : 0x20BA48 (objet), 0x2D02C, 0xAA26 (son), 0xC926, 0xC9D8, 0xCAC0, 0xD316 (à apparier ou porter).
- **Méthode retenue pour tout le code DM** (fin de round, minuterie, barre de vie, arbitre, pièges) : un outil de portage générique — fermeture du code, recopie contiguë dans la banque, appels vers le moteur WH2 → routines WHP appariées, variables WH2 → variable WHP (table ci-dessus, vérifiée à la main pour chaque variable utilisée) ou, pour les variables propres au DM, RAM libre de WHP (0x105F10+, hors de la zone de sauvegarde du MODE SELECT), arrêt sur toute référence non résolue.

## Règles du deathmatch WH2 — CONFIRMÉES en jeu (20/11)
Mesures WH2 (`tools/mame/wko.lua` joueur inactif, `wko3.lua` stick gauche/droite + bouton A pendant le compte ; image `docs/wh2_dm_compte.png`) :
- Vies de départ 0x77 chacune ; **barre unique** : la somme reste 0xEE (au K.-O. : 0xFF / 0xEE).
- K.-O. → `$4137` = 0xFF, chutes `$6026` + 1 ; ~175 images plus tard `$4137` = 0xFE : **l'arbitre compte de 1 à 10**, bulle « BANG! » avec manette et bouton.
- **Se relever = secouer le stick + bouton** (marteler les boutons seuls ne suffit pas). Joueur relevé avec **0x3C** de vie après la 1re chute, **0x1E** après la 2e, pris sur la barre de l'adversaire.
- **3e chute : impossible de se relever** → compte jusqu'à 10 (`$4137` = 0xFD) → fin du combat (`$41DA` 1→5, `$3004` = 3 : fin de partie en 1 joueur).
- Joueur inactif dès la 1re chute → perd au compte de 10.

### Lecture du code correspondante
Machine à états DM (`$41DA`, minuteur `$41DC`, sous-état `$4146`, KO en cours `$4137`), WH2 0xC02E / 0xC258-0xC6CE :
1. **Au tapis** : quand la vie d'un joueur (`$600C`) vaut 0xFF, son compteur de chutes `$6026` augmente, le joueur est noté dans `$4148`, `$4137` = KO en cours, 0x280 images d'attente.
2. **Attente** que les deux joueurs soient stabilisés (au sol, dans les bornes `$4102`, états `$60DB` < 0x40, `$6058` = 0, `$6046` = 0) ou fin du délai.
3. **Compte à 10** : 3 objets créés — 2 chiffres du compte (images WH2 0x5E48-0x5E7C selon `$41DC`, position 0x9000/0x9400) et un objet « relevé » pour le joueur au tapis **s'il a moins de 3 chutes** (`$6026` < 3) et n'est pas hors jeu (`$602F`) → il se relève (WH2 0xD316 = WHP 0x13102, paramètres 0xC67A).
4. Compte terminé (`$4137` = 0xFD) → fin du combat (`$41DB` = 3, puis états 1 → 5 : attente, affichage du vainqueur 0xCAC0, `$4121`+1, état de jeu suivant `$3004` = `$41DB`, mise à jour de la liste des adversaires battus `$413E`).
5. Temps écoulé (états 1-2, 0xC2D2/0xC33A) : comparaison des joueurs (0xC852), désignation du vainqueur (0xC9D8 pour chacun), `$306F`.
Conséquence : la règle DM de WH2 est une **règle des 3 chutes avec compte à 10**, pas un simple KO. La porter suppose d'interagir avec les états des persos WHP (relevé, positions) : routines partagées appariées une à une (0x2D02C = WHP 0x45FD4, 0xAA26 = WHP 0x10D7C, 0xD316 = WHP 0x13102 ; 0xC926, 0xC9D8, 0xCAC0, 0x20BA48 : versions modifiées dans WHP, à apparier à la main — ex. WHP 0x129EE ≈ WH2 0xC9D8 sans le compteur de victoires).

## Code WHP qui dépend du numéro de stage (relevé complet, 20/11)
Recherche de toutes les références à `$3005(a6)` dans WHP. Pour nos ids DM 0x15-0x1C pendant un combat :
- **Traités** : 0x17C0A objets de stage (`sw_obj`), 0x1D350 titre de stage (`B2_TITLE`), chargement du décor (tables 0x164D6/0x168D6/0x16916/0x16936/0x16976/0x17774, entrées 0x15-0x1C remplies ou par défaut).
- **Sans effet** : 0x11198 (choix du stage WHP, exécuté avant notre crochet), 0x1725A (table 0x17268 : ids ≥ 0x0C → `rts`), tests d'ids précis (0x01, 0x05, 0x0A, 0x0B, 0x11, 0x17, 0x20) qui ne visent pas nos ids, sélecteur de stage debug 0x46ED2.
- **À traiter** : 0x5C4A2 et 0x5C814 = événements de stage WHP (table indexée par `$3005 & 0x0F`) appelés par la fin de round WHP (0x11C96) → en DM ils lanceraient les événements des stages WHP 5-0xC ; à court-circuiter dans l'aiguillage de la fin de round DM. 0x10F12 = musique de stage (table 0x10F24 : 0xFF pour nos ids) → à remplacer par la musique WH2.
- **Branchement de la fin de round DM** : WHP 0x11C8E (objet fin de round : `$3004` = 2, `jsr 0x5C4A2`, machine `$41DA` 0x11C9C) ↔ WH2 0xBFDC. Plan : aiguillage sur 0x11C96 → en DM, pas d'événement de stage WHP et machine DM portée (WH2 0xC02E) à la place de 0x11C9C.

## Fait : répartiteur TRAP #15 et barre de vie unique (20/11, 0h35)
- **Place en ROM fixe** : WHP n'a plus un octet libre (fin des deux moitiés pleines) ; seuls les blocs debug gardés par `$30CD` sont morts (la routine 0x4D534 qui les contient est vivante : calcul des dégâts). → **Répartiteur unique sur TRAP #15** (vecteur 0xBC, inutilisé par WHP : BIOS par défaut 0xC00402) : chaque branchement remplace `jsr X.l` par `trap #15 ; .long X` (6 octets, rien en plus en ROM fixe). En combat DM (`DMACT` = 0x105F02, posé par le crochet de stage avec la banque), la cible est cherchée dans la table de la banque DM (0x2F8800 : paires cible WHP → routine DM), sinon la cible WHP est appelée. Cadre RTE reconstruit : SR et indicateurs d'origine conservés. Les anciens aiguillages (14 octets chacun) sont remplacés ; les sites qui n'étaient pas des `jsr` passent par de petits relais (`th_ttl`, `th_life`, `th_dmg`).
- **Vies de départ** (WHP 0x103B2, relais `th_life`) : en DM 0x77 / 0x77, chutes `$6026` = 0 (WH2 0x9FEE).
- **Barre unique** (WHP 0x4D9C2, relais `th_dmg` ; WH2 0x359F2) : ce que perd la victime, l'attaquant le gagne, plafond 0xEE, K.-O. si l'attaquant atteint 0xEE ou si la victime passe sous 0. **Dégâts WHP mis à l'échelle ×0x77/0xC0** (arrondi, minimum 1) : dans WH2 la vie DM (0x77) vaut une vie normale (0x76) ; dans WHP la vie normale vaut 0xC0 et ne tiendrait pas, doublée, dans un octet. Seuil « vie basse » WHP (`$607D`, 0x61/0xC0) ramené à 0x3C.
- **Mesuré** (`tools/mame/tug.lua`) : en DM, vies 0x77/0x77 puis somme constante 0xEE coup après coup ; en NORMAL, WHP inchangé (0xC0 chacun, baisse indépendante).
- Reste visible : barres affichées par WHP (deux barres graduées pour 0xC0) → affichage de la barre unique WH2 à porter ; minuterie 99 → 200.

## Minuterie 200 et affichage DM — relevé et plan (20/11, 0h45)
- **Variable** : WH2 DM utilise le mot `$4108` (BCD 0x0200), WH2 normal et WHP l'octet `$4109`. **`$4108` n'est utilisé nulle part dans WHP** → la minuterie DM s'y loge telle quelle.
- **Départ** : WHP 0x10148 `move.b $3414,$4109` (6 octets → site TRAP, relais) ; DM : `$4108` = 0x0200 (WH2 0x9E8A).
- **Décompte** : WHP 0x11764-0x11785 (octet BCD, puis affichage 0x117C2, puis test de fin de temps) → site TRAP ; DM : décompte BCD sur 16 bits (WH2 0xBAEA-0xBB02), test du mot entier.
- **Affichage DM** (WH2 0xBBD8) : 3 petits chiffres sur la couche texte (FIX) en 0x7263, palette 6 : 0xDEAC (BCD → ASCII, autonome, recopiable) puis 0xE020 (= WHP 0x13EC0, apparié). Les gros chiffres en sprites de WHP (`$41F0`, 0x117C2, HUD 0x45DCC-0x45E42) ne doivent pas apparaître en DM.
- **Points d'attention** : le code WHP qui lit l'octet `$4109` (IA 0x4A1DC…, bonus de temps 0x12B5E, fin de round 0x11D5C, événements 0x5C616…) verrait l'octet bas de 200 (0x00 au départ) : à revoir un par un (le bonus de temps DM WH2 utilise le mot : 0xCB10/0xCB58).
- **Barres de vie** : dans WH2 ce sont des caractères de la couche texte (tampon `$41E0`, impression 0x2021C4) ; la barre unique DM est le chemin 0x2CAA4 (zone de couverture DM 0x2CAA4-0x2CB88, + 0x2D0BA/0x2D116/0x2D16E). Ses codes de caractères désignent des dessins de la **S-ROM de WH2** : il faudra recopier ces dessins dans des emplacements libres de la S-ROM de WHP (et vérifier les palettes de la couche texte).

## Fait : minuterie DM à 200 (20/11, 7h)
- **Mot DM séparé** `DMTIME` (0x105F04, BCD) : départ 0x0200 (relais `th_tinit`, site 0x10148), décompte BCD 16 bits chaque seconde (relais `th_tick`, site 0x11764-0x11785 remplacé par `trap #15` + `bne.w 0x116B2`). L'octet WHP `$4109` suit min(temps, 99) : le code WHP qui le lit (IA 0x4A1DC/0x4A356/0x4A3F4, test « < 14 » 0x200C9E, fin de temps) voit une minuterie cohérente. Fin de temps : suite WHP inchangée (0x11786).
- **Affichage** : 3 petits chiffres sur la couche texte en 0x7263 comme WH2 (0xDEAC recopié, impression WHP 0x13EC0 = WH2 0xE020) ; les gros chiffres en sprites de WHP ne sont plus dessinés en DM.
- **Couleur** : chiffres identiques dans les deux S-ROM (0x30-0x39) ; seule la palette diffère. Palette de texte **13** libre en combat (mesuré : combats DM/normal et 11 min de démo WHP, palettes 0-15 utilisées = 0, 4, 6, 7, 8, 9, 10, 11, 15) → chargée avec la palette 6 de WH2 (emplacement DM 62) après la pose des palettes du stage (site 0x100A4, `B2_AFTPAL` : table WHP 0xB5F2 + copie 0xB606, donc conservée par les fondus). Résultat : chiffres jaune-orange à contour bleu, comme WH2.
- Mesuré (`tools/mame/tim.lua`) : DM 200 → 199 → 190… ; NORMAL inchangé (99, gros chiffres).
- Zone de code des banques DM portée à 4 Ko (0x2F8800-0x2F97FF) ; place libre restante 15-18 Ko par banque.

## Fait : barre de vie unique à l'écran (20/11, 7h15)
- **Branchement** : WHP 0x45472 (`bsr 0x454C8` barres des 2 joueurs + `bsr 0x45668`) → relais `th_bars` ; en DM `B2_BARS` dessine la barre WH2 puis continue l'affichage WHP (0x45668). Mode NORMAL : barres WHP inchangées (vérifié).
- **Construction** : WH2 0x2CAAA-0x2CB41 recopié tel quel (lit la vie affichée du joueur 1 `-$1FF3(a6)` = `$600D` ; 30 caractères ; tables internes relatives au PC), tampon `0x105F10`.
- **Impression** : WH2 0x2021C4 = WHP 0xD388 (même aiguillage `$2C2`), mais avec un compte WHP avance d'une ligne → impression caractère par caractère, colonne suivante +0x20 (comme les barres WHP 0x4562E). Lignes 0x70A5 / 0x70A6 (−2 si `$340F`), comme WH2.
- **Dessins** : les 50 dessins de la barre WH2 (S-ROM WH2 0x362-0x36A, 0x372-0x37A, 0x380-0x39F) sont recopiés dans la S-ROM de WHP sur des emplacements **vides et jamais écrits** (relevé `tools/mame/fixtiles.lua` : 11 min de démo + combats DM/normal ; 165 emplacements vides jamais écrits) : ligne du haut 0x406…0x4EB, ligne du bas 0xA0F…0xAD3 ; traduction des codes à l'impression (`bartab.bin`). Contrôle à la construction : chaque emplacement remplacé est bien vide.
- **Palette** : palette de texte 1 (libre en combat, mesuré) = palette 1 de WH2 (emplacement DM 61), posée avec la palette 13 (`fixpal`).
- Résultat : barre rouge (joueur 1) / bleue (joueur 2) dont la frontière suit les coups, comme WH2 (vidéo `whpdm_barre_minuterie_dm.mp4`).

## Fait : objets DM de WH2 affichables par WHP (20/11, 13h)
- **Images** : les numéros d'image des objets DM de WH2 pointent, dans WHP, vers l'image vide 0x272800 (WHP a retiré le DM en gardant la numérotation). Les images WH2 sont recopiées **sous le même numéro** dans la table d'images 0x262800 de chaque banque DM : arbitre 0x4AB0-0x4B1C, chiffres du compte et lettres 0x5E48-0x5ED8, « BANG! » 0x57F4-0x57FC (≈ 2,1 Ko par banque). Types 2 et 3 seulement (WHP n'a gardé que ceux-là) ; octet bas des attributs |= 0x40 (dessins WH2 à +0x40000 en C-ROM) ; entrées « changement d'attributs » des cartes de type 2 vérifiées sans palette relative.
- **Palettes** : WH2 0x77 (arbitre), 7 (chiffres), 0x5C (BANG), 8 (lettres) → emplacements DM 48-51 → palettes 0xF0-0xF3 en combat DM (0xD6-0xFC mesurées vides en combat DM), posées par `fixpal`.
- **Non porté** : objet compagnon de l'arbitre (WH2 0x4F936, stage WH2 0x12 = WHP 0x15) : images de type 0 que le moteur de WHP ne sait plus dessiner. Désactivé pour l'instant (à convertir en type 2).

## Fait : règle du K.-O. du Deathmatch (20/11, 13h40)
- **Branchement** : WHP 0x11C96 `jsr 0x5C4A2` (événements de stage WHP, objet de fin de round) → `trap #15` ; en DM → `B2_RE` (pas d'événements de stage WHP en DM). Mode NORMAL : inchangé (vérifié : K.-O., bonus, round 2).
- **Variables** (zone libre 0x105F06-0x105F0E) : `CNT` = WH2 $4137, `C46` = $4146, `C48` = $4148, `CTIM` = $41DC (mot), `INTRO` = $4338 (présentation DM pas encore portée : 0).
- **Chute** (WH2 0xC268) : vie 0xFF → chutes +1, `CNT`=0xFF, `$4120`=0xFF (joueurs figés, même sens dans WHP), `CTIM`=0x280, appel WHP 0x45FD4 (= WH2 0x2D02C) ; la machine de fin de round WHP est sautée tant que le compte est actif.
- **Attente puis compte** (WH2 0xC4A0) : WH2 attend que les deux joueurs soient au repos (états WH2 < 0x40). **Adapté** : WHP a renuméroté les états (0x180 par perso) ; on attend que le joueur à terre soit dans l'état WHP « K.-O. au sol » 0x140, ou la fin du délai 0x280. Puis `CNT`=0xFE et 3 objets : chiffre (WH2 0xC570), « 0 » du 10 (0xC5E2), BANG! (0xC614/0xC662, au-dessus du joueur humain qui peut encore se relever). Premier chiffre = octet fort du délai restant, comme WH2.
- **Arbitre** : code WH2 0x4F8E6-0x4FEBC (+ 0x2B078) **recopié et relogé** à 0x2FA000 (`wh2port.py` : longs internes décalés, appels externes WH2 → WHP : 0x20B9E0→0xF85C, 0x200A30→0x9C46, 0xAA26→son WH2, 0xD96E→0x1375A ; variables a6 WH2 → zone DM). Seule modification : le test « joueur dans l'état compté de WH2 » (`$60DB` = 0x10, état absent de WHP) devient `CNT` = 0xFE. C'est l'arbitre qui compte (40 images par chiffre, voix WH2 0xE0+n via la banque son WH2).
- **Relevé** (WH2 0x2559A) : joueur humain : chaque nouvelle action (`$3401`/`$3405`) +1 dans `$6027` ; seuils WH2 0x256B6 : 100 à la 1re chute, 140 à la 2e ; pas de relevé à la 3e chute ni après 9. Vies après relevé (WH2 0x256BA) : 0x3C/0xB2 puis 0x1E/0xD0. **Vérifié** : relevé au compte de 5 avec 0x3C/0xB2, identique à la mesure WH2. Ordinateur : tirage WH2 (table BIOS 0xC04200, une fois toutes les 64 images, compte 5 à 9).
- **Écarts connus** :
  1. Animation : WHP a refait les personnages ; les états WH2 « allongé pendant le compte » (0x10) et « se relève » (0x11) n'existent pas. On garde l'état WHP « K.-O. au sol » (0x140) pendant le compte et on utilise la chute WHP 0xA5 pour le relevé (`GETUP` 0x105F0E, réglable).
  2. Niveau de l'ordinateur pour le relevé : WH2 utilise le masque des adversaires battus ($413C) ; équivalent WHP non trouvé → niveau 1 (l'ordinateur se relève rarement).
  3. Fin du combat : après le 10, on rend la main à la séquence de K.-O. de WHP (« YOU WIN », bonus) ; match décidé en un round (`$4121` = 0x40 → branche « dernier round » de WHP 0x11E68). Les états de fin de WH2 (arbitre qui lève le bras, `C46` = 2/3) ne sont pas portés.
  4. Écran noir ~20 images au coup final : effet K.-O. de WHP, conservé (à comparer avec WH2).
  5. ~~Vie affichée forcée à 0~~ remplacé (20/11, 14h) par le vrai code WH2 : la vie affichée en DM est mise à jour par WH2 0x36468/0x364BE (relogé, appelé depuis WHP 0x10586 par TRAP #15) : ±1 toutes les 2 images vers la vraie vie, 0xFF → 0, plafond 0xEE. Le compteur WHP (−2, sans test de passage sous 0) faisait clignoter la barre pendant le compte.
- Vidéo : `whpdm_ko_compte_arbitre.mp4`.

## Relevé : pièges des stages DM de WH2 (20/11, 14h15) — à porter
- **Création** : WH2 0x2A080 (appelé au début du combat, 0x9F04) saute par la table 0x2A094 indexée par `$3005 & 0x3F`. Stages DM : 0x12→0x2ACEC, 0x13→0x2AB90, 0x15→0x2AAFC, 0x16→0x2ADF6, 0x17→0x2AF2C, 0x19→0x2A7AA, 0x1A→0x2AD6E, 0x1C→0x2A194 (rien : pas de piège).
- **Objets** : chaque gestionnaire crée des objets aux deux murs (coordonnée monde `$42` = 0xFFFFE380 à gauche, 0x13C00 à droite ; 0x2A7AA en crée 6), allocation WH2 0x20B9E0 (= WHP 0xF85C). Images : 0x2BBC/0x2BCC (0x12), 0x2BC4/0x2BC8 (0x13), 0x2BDC (0x15), 0x2F48/0x2F4C (0x16), 0x2FF0 (0x17), 0x21BC (0x1A), animations par script 0xD316 (= WHP 0x13102) pour 0x19/0x13. Suivi du défilement : 0x2AFDA / 0x2B09E / 0x2B0FE ; visibilité : 0x2B12A (0x20B4A2).
- **Contact** : 0x2C102 et variantes (0x2BE5E, 0x2BE92, 0x2BF22, 0x2C1C8, 0x2C24E, 0x2C334, 0x2C3FE, zone 0x2BE3C-0x2C7A0) : si joueurs non figés (`$4120`), boîte de l'image du piège lue dans la table 0x260000 [n° d'image], test de recouvrement 0x20410C avec chaque joueur ; si touché et `$6058`/`$603E` à 0 : `$603E` = 0xFF, n° d'attaque (ex. 0x412) → 0x2C692.
- **Dégâts** : 0x2C692 : `$6050` = n° d'attaque, bit 6 de `$60D6`, 0x2C6BE (table 0x3084A + 0x35BA4 → `$6044/$6045`), `$6046` = 3, `$60C0` = 0xFF, puis 0x35826 (application des dégâts, **l'adversaire est crédité** : tir à la corde). Pour ces coups, la mise à jour du personnage à 0x1F616 consomme le bit 6 et sélectionne l'état de réaction. Sons 0xAA / 0xA3 (0x2AAB6) sur certaines images (0x240C, 0x244C).
- **Équivalents WHP trouvés (trace d'un coup, 20/11)** : application d'un coup WHP 0x4BC14-0x4BC2E (`$6050` = n° d'attaque, 0x4C14E = WH2 0x2C6BE : table pointée par 0x2000A0 au lieu de 0x3084A, 0x4C9E0 = WH2 0x35BA4, `$6044/$6045`, `$6046` = 2 chez WHP / 3 pour un piège WH2), puis 0x4D534 (application des dégâts, contient le crochet DM 0x4D9C2). **Boîtes de collision** : le test de recouvrement WH2 0x20410C existe dans WHP en 0xAC80 (même structure), avec la table des boîtes de corps WHP 0x242800 [n° d'image] au lieu de WH2 0x260000. Les boîtes d'attaque des coups WHP sont indexées par n° d'attaque (`$60F8`, table pointée par 0x200074, 0x4BBAE), pas par image. Pour les pièges : boîtes WH2 (0x260000 [image du piège]) recopiées dans la banque et passées à WHP 0xAC80 (d1-d4, a0 = joueur, a5 = piège).
- **Fermeture du code des pièges** (`tools/build/dm/trapclos.py`, depuis les 7 gestionnaires) : ≈ 4 Ko, plages 0x2A7AA-0x2AA70, 0x2AAB6-0x2AC52, 0x2AC5E-0x2ACAC, 0x2ACB8-0x2AF18, 0x2AF22-0x2AFC0, 0x2AFDA-0x2B010, 0x2B09E-0x2B0E6, 0x2B0FE-0x2B156, 0x2BE5E-0x2BFFA, 0x2C00C-0x2C082, 0x2C102-0x2C15E, 0x2C1C8-0x2C4CC, 0x2C4E8-0x2C5A4, 0x2C692-0x2C6F8, 0x2C71C-0x2C786, 0x2C794-0x2C7EA ; scripts d'animation 0x2AA70, 0x2AC52, 0x2ACAC, 0x2C082, 0x2C4CC, 0x2C5A4.
- **Correspondances WH2 → WHP** : 0xD316→0x13102, 0xD3C8→0x131B4, 0x200A30→0x9C46, 0x20410C→0xAC80, 0x20B3CA→0xF5C4, 0x20B4A2→0xF69C, 0x20B9E0→0xF85C, 0xAA26→son WH2. **Absents de WHP** : 0x20B242 (placement des objets en coordonnées du décor, via `$500(a6)` du panorama WH2 déjà porté) → à recopier ; 0x20B92E (allocation 0x8800/9) → enveloppe à écrire ; 0x357BE (étincelle d'impact) ; dégâts : numéros d'attaque WH2 (index = n°>>6, table 0x3084A, 0x35BA4, 0x35826) incompatibles avec WHP (n°>>7, tables pointées par 0x2000A0 / 0x2000BC, 0x4C9E0, 0x4D534) → valeurs WH2 précalculées à la construction et dégâts appliqués par le chemin WHP jusqu'au crochet DM 0x4D9C2.
- **Placement des pièges** : les objets pièges sont placés par WH2 0x20B242 (0x20B242-0x20B3A6, sans appel externe) par rapport au défilement ligne à ligne du sol : pointeur `$500(a6)` (= 0x108004 dans WH2) et table `$600(a6)` (0x50 valeurs par ligne, calculée par WH2 0x20939E / 0x2094B6, **hors de la partie du panorama déjà portée**). Mesuré en combat DM : WH2 `$500`=0x108004 et table remplie ; WHP R `$500`=0 et table vide. Il faut donc porter aussi ce calcul (et vérifier au passage que la perspective du sol des stages DM est complète).
- **Perspective du sol (constaté 20/11, 14h30)** : comparaison WH2 stage 0x13 / WHP R stage 0x16 : dans WH2 les joints du sol sont **obliques** (défilement ligne à ligne), dans WHP R ils sont droits → la perspective du sol des stages DM manque (WHP n'a aucun effet ligne à ligne : son interruption timer 0x901E → 0x92D8 ne fait qu'acquitter). Mécanisme WH2 :
  - init (0x209290, appelée vers 0x20924E au chargement du stage, WH2 0x10F80) : registres du timer (0x209300 : `$528/$52C/$530`, `$2C2`|0xB0 → 0x3C0006), copie en RAM du code VBL 0x209362 → 0x10E900 et de l'interruption timer 0x2093C6 → 0x10EA00 (vecteur 0x68 de WH2 = 0x10EA00), adresse VRAM écrite dans le code RAM (0x10EA0A = `$246`+0x8400 : SCB4, position X du sprite du sol), tables `$540`/`$700` ;
  - chaque VBL (WH2 0x2000BC `jsr 0x10E900`) : timer reprogrammé, USP = `$600(a6)` ;
  - chaque ligne (interruption timer) : `(USP)+` → VRAM (X du sol), puis a6 = 0x108000 ;
  - table `$600` (0x50 lignes) recalculée par 0x2093F2 après chaque défilement (WH2 0x10F86, 0x131B8-0x131E8).
  - À porter avant les pièges (ils se placent sur cette table via 0x20B242).
- **Données d'attaque des pièges (WH2)** : n° 0x410 (0x2BF1A), 0x411 (0x2C074, 0x2C538), 0x412 (0x2C14C), 0x413 (0x2C298). Dégâts (table WH2 0x34912 [n°]) : 0x0A pour tous. Octets de réaction `$6044/$6045` (table système WH2 0x3084A[0x10] = 0x340A6, [n° & 0x3F]) : 0x410 → FF 20, 0x411/0x412 → 00 00, 0x413 → FF 10. Table système WHP (index 19 de 0x2000A0 → 0x240D1C, dégâts 0x2000BC → 0x24121C, n° WHP = 0x980 + sous-n°) : **vide** pour ces sous-n° → à remplir dans les copies de banque DM (dégâts WHP 0x10 → 0x0A après l'échelle DM ×0x77/0xC0).
- **Chaîne d'un coup WHP** (attaquant a5 = joueur, victime a0) : 0x4BEDA, 0x4BEB2, 0x4BE00, 0x4BE8C, `$6050`, 0x4C14E, 0x4D534 (dégâts), 0x4C884, 0x4C20E, 0x4CB42 — lit de nombreux champs joueur de l'attaquant (`$60F8`, `$605C`, `$6033`…) : inutilisable telle quelle avec un objet piège comme attaquant. **À trouver** : la chaîne WHP « projectile → joueur » (objet attaquant), plus proche du cas des pièges.
- **Stage WH2 0x13 (WHP 0x16, usine)** : murs fixes 0x2BC4 / 0x2BC8 (suivi 0x2AFDA) + une **scie** qui parcourt le sol (0x2AB90 : objet à y 0x4F00, vitesse `$E` 0x100, animations 0x2AC52 / 0x2ACAC, son 0xBE une image sur deux à l'écran), rebondit sur les bords de l'écran (0x2C1C8 / 0x2C24E, `$74` suit la caméra via `$3014`) et touche les joueurs (n° 0x413).
- **Coup de piège** (`trap_hit`) : WH2 0x410–0x413 → WHP R 0x990–0x993. Le portage garde les codes de réaction et le transfert à l'adversaire. `TRAPDMG` transmet la base de 10 à `B2_DMG`, qui applique les conditions WH2 avant le transfert.
- **Filtrage du contact**. WH2 0x204350 saute une cible avec X ≥ 0xF800. Le moteur WHP à partir de 0xAE94 ne le vérifie pas. Le relais des pièges rejette ce candidat et reprend la recherche au slot suivant sans modifier les objets en RAM. Le seuil X ≥ 0xFC00 pour le piège et la géométrie des boîtes de joueur WHP sont conservés. Les objets stockent Y à `+0` et X à `+2`.
- **Vérification du contact sur 68000** : à géométrie comparable dans les deux formats de boîte, les 66 écarts de l'ancien relais ont disparu sur 4 096 scénarios synthétiques, dont deux où une seconde cible valide doit être trouvée. Les 324 cas ciblés de bordure concordent aussi. Le résultat compare Z, le nombre de contacts, la cible et le compteur de recherche. La fréquence de contact en match dépend encore des animations et des boîtes réelles.
- **Parité des dégâts mesurée le 23/11/2026** : WH2 réduit les dégâts à 6 si le bit 5 de l'adversaire est actif ($60E2 en octet dans WH2, $60E3 dans le mot WHP). Le bit 7 de la victime ($60D6) a priorité et donne 1, 2, 3 ou 4 points selon que la vie soit ≤ 29, ≤ 58, ≤ 87 ou au-delà. Les 16 lignes de la table WH2 0x348D2 ont les mêmes paliers. Le transfert reste bloqué quand $410A est actif. Dans le cas du bit 7, le relais rejoint les garde-fous et le traitement du K.-O. de WHP à 0x4D9AE, après le filtre WHP qui exclut les nouveaux numéros de piège.
- **Vérification 68000** : 2 080 cas appariés entre la ROM WH2 d'origine et les routines WHP R assemblées avec le répartiteur TRAP #15. Comparaison des deux vies, du code et du type de réaction. Couverture des quatre attaques, des deux victimes, des seuils, des protections du combat et de la saturation. Le chemin des coups ordinaires du Deathmatch a aussi donné le même résultat qu’avant le correctif dans 240 cas. L'essai en match reste ouvert pour le rendu, le recul et le moment du contact.
- **Format des images des pièges** : toutes de **type 0** (format compressé de WH2 0x20A05C, absent du moteur WHP comme le compagnon de l'arbitre) → conversion en type 2 à la construction (décodage : palette + octet haut de tuile en tête, puis par colonne : octet bas de tuile, 0 = vide, 1 = échappement [octet d'attributs : bit 7 = une seule case, bit 6 = palette suit, bit 5 = octet haut suit]).
- **Pièce commune** : `wh2port.port_multi` (blocs non contigus relogés bout à bout, déplacements pc-relatifs recalculés) ; `trapport.py` : fermeture d'un gestionnaire de stage, scripts, images (stage WH2 0x13 : 1,2 Ko de code, images 0x2100-0x2114, 0x2BC4, 0x2BC8).
- **Images des pièges** : 0x2100-0x2190, 0x21BC, 0x2300-0x2330, 0x2408-0x2460, 0x2BBC-0x2BDC, 0x2C40-0x2C5C, 0x2F48, 0x2F4C, 0x2FF0. Attention : 0x2408-0x2438 sont des images **utilisées** par WHP → ces scripts devront être déplacés vers une zone de numéros vides (ex. 0xE57C-0xF000), base du script décalée.
- **Images des murs** : même méthode que pour l'arbitre, avec réutilisation des numéros quand ils sont vides dans WHP.

## Réactions des personnages touchés par les pièges (23/11/2026)

WH2 0x1F616 et WHP 0x2DAD6 consomment le bit 6 de `$60D6` et lisent une table d'états distincte au sol ou en l'air, avec le seuil `Y > $4102(a6)` pour la branche aérienne. WHP R laissait les valeurs génériques 0xA0 au sol et 0xB4 en l'air pour les quatre attaques. Le constructeur remplit maintenant les quatre entrées des deux tables WHP dans chacune des six banques DM.

| Attaque WH2 → WHP R | WH2 au sol | WH2 en l'air | WHP R au sol | WHP R en l'air |
| --- | --- | --- | --- | --- |
| 0x410 → 0x990 | 0x73 | 0x72 | 0xA8 | 0xB8 |
| 0x411 → 0x991 | 0x6A | 0x7A | 0xC6 | 0xC7 |
| 0x412 → 0x992 | 0x6B | 0x7B | 0xBE | 0xBF |
| 0x413 → 0x993 (scie) | 0x69 | 0x72 | 0xAE | 0xB8 |

Mise à jour du 26/11 : dans les stades concernés, WHP R utilise les états 0xC8/0xC9 pour 0x411, 0xCE/0xCF pour 0x412 et 0xB3/0xB7 pour 0x410 et 0x413. Ce sont les scripts de WH2, traduits. Le tableau ci-dessus décrit l'état d'avant.

Les projections 0xA8 et 0xB8 et le recul de la scie 0xAE utilisent les scripts natifs de WHP. Les paires 0xC6/0xC7 et 0xBE/0xBF utilisent ses réactions électriques, avec des suites distinctes pour les deux attaques. Le moteur WHP garde sa sélection propre en cas de K.-O. et la variante 0xAF de la réaction 0xAE. Les dégâts, les codes `$6044/$6045` et la banque utilisée en mode NORMAL gardent leurs données.

**Vérification 68000**. Les tables écrites par le constructeur ont été chargées en mémoire. L'exécution des routines d'origine a confirmé l'état choisi jusqu'à son initialisation dans 1 520 scénarios WHP et 1 280 scénarios WH2, pour les deux joueurs, dans les deux orientations et de part et d'autre du seuil sol/air. Le banc a aussi couvert 32 cas de K.-O. par jeu et les deux cas de la variante 0xAF. Le scénario MAME journalise désormais l'état réellement écrit par WHP hors K.-O. Le rendu et la trajectoire complète restent à vérifier en match.

**Recul après contact avec le mur (0x410 → 0x990)**. WH2 utilise `$605A = 0x81` pour pousser le joueur à droite depuis le mur gauche et `0x80` pour le pousser à gauche depuis le mur droit. Des scripts WHP de l'état au sol 0xA8 orientent le recul selon le sens du personnage. Après la mise à jour du script et avant le déplacement (WHP 0x2D088), le relais DM applique le sens du mur pendant la première phase de recul. La valeur absolue de la vitesse de WHP est conservée. L'état aérien 0xB8 exploite déjà `$605A`.

Les traces 68000 couvrent 70 mises à jour par scénario. Sur 304 cas près des deux murs, 16 reculs vers le mauvais côté ont été corrigés. Le premier déplacement garde le même instant et la même amplitude qu'avant la correction. Les 304 passages par le chemin NORMAL du répartiteur et 88 cas de pièges hors correction ont conservé les mêmes traces. Les mesures portent sur la routine de réaction et le déplacement du joueur, avec une position initiale imposée.

**Comparaison visuelle WH2 / WHP R des coups de piège (25/11)** : 8 images toutes les 6 images après le premier coup (`tools/mame/tsnap.lua`), même stage forcé dans les deux jeux.
- **Scie de l'usine** (WH2 0x13 / WHP R 0x16, n° 0x413) : même enchaînement, étincelle à +6/+12, éclaboussure rouge à +18, victime projetée en l'air de +24 à +42. Déplacement 30 images après le coup très variable dans les deux jeux (WH2 de −11 072 à +1 536 sur 10 coups, WHP R de −2 400 à +1 376 sur 8, nul contre un mur). Sens par rapport à la scie non comparé (scie non repérée parmi les objets). **Revu le 26/11 : écart réel de trajectoire.** Avec le script natif WHP 0xAE (impulsions directes 0x3C0 / −0xF0), la victime montait 30 % plus haut (sommet +0x15A0 contre +0x10C8) et retombait vers +44 au lieu de +56. Le constat « aucun écart » du 25/11 reposait sur le seul déplacement horizontal à +30 : il était insuffisant. Projection de WH2 portée (ci-dessous).
- **Mur de pointes** (WH2 0x17 / WHP R 0x19, n° 0x410) : identique au même rythme (étincelle +12, éclaboussure +18, victime plaquée jusqu'à +36, chute à +42).
- **Explosions** (stade WH2 0x15 / WHP R 0x17 et jungle WH2 0x16 / WHP R 0x18, n° 0x411) : les objets du piège sont présents dans les deux jeux (colonnes d'explosion de la jungle). **Écart sur la victime** :
  - Dans WH2, elle prend l'image 0x5800, une grande flamme, quel que soit le personnage (vérifié sur les personnages 02 et 0x0E). Elle est projetée de 0x1800 en 24 images, de façon constante.
  - Dans WHP R, elle joue la réaction de brûlure du personnage WHP (boules de feu, puis silhouette brûlée ; image 0x778C pour Hanzo). Elle est projetée d'environ 0x466D en 24 images, soit près de 3 fois plus loin. **Corrigé le 25/11 : réaction de WH2 portée (ci-dessous).**
- **Éclair** (WH2 0x19 / WHP R 0x1A), relevé le 26/11 avec `flamelog.lua` (motif d'aller-retours de `stgtrap.lua`). Dans WH2, la victime reste électrocutée sur place environ 70 images : squelette propre au personnage, image de choc, étincelles et bourdonnement 0xC0 à chaque image. Elle est ensuite projetée en l'air comme pour la flamme et se relève à +149. Dans WHP R, la réaction 0xBE de WHP (palette clignotante, petit saut) rendait le contrôle vers +96. **Corrigé le 26/11 : réaction de WH2 portée (ci-dessous).**

**Réaction « flamme » de WH2 aux explosions : relevé pour le portage (25/11, décision de Nicolas : reprendre la réaction de WH2)**
- **État** : coup 0x411 → état 0x6A au sol, 0x7A en l'air. Index d'état = `$64` (base du personnage) + état ; script = WH2 `0x80000[4×index]`, gestionnaire = WH2 `0x5227C[4×index]`. Le gestionnaire de 0x6A est commun à tous les personnages (WH2 0x23A82 : moteur de scripts 0x1FA72, test d'atterrissage) ; chaque personnage a sa propre copie du script.
- **Format des scripts** (interpréteur WH2 0xF46C, identique dans WHP à 0x15696) : image (mot), attributs (long), commandes négatives avec paramètres, durée (mot positif). Mots spéciaux en tête d'entrée : `FFFF` fin, `FFFE n p` boucle, `FFFD` attributs seuls, autre valeur = changement d'état. Différences de WHP : images jusqu'à 0xFEFF (commandes à partir de 0xFF00), changement d'état sur deux mots (état, paramètre) au lieu d'un mot (paramètre:état).
- **Commandes du script** : 8 (vitesse et accélération horizontales) et 0xC (vitesse verticale et gravité), indices dans les tables WH2 0x87756 / 0x877D6 / 0x87856 / 0x878D6 ; **identiques dans WHP** (mêmes routines, tables identiques à 0x6A7EA / 0x6A86A / 0x6A8EA / 0x6A96A). 0x60 (« à l'atterrissage : état, phase ») : WH2 deux octets ; WHP deux mots (`$60B0` = état relatif à `$64`, `$60E4` = phase, lus en 0x1534A) ; WHP a aussi 0x4C (0x1591A) = « à l'atterrissage : même état, phase N ».
- **Script de flamme** (personnage 0 de WH2, 0x91730 ; 3 variantes très proches sur 14 personnages) :
  - ph0 : image 0x5800, attributs 0x40010503, vitesses 8:0A07 et C:0B01, atterrissage → même état phase 6 ;
  - ph1-4 : images 0x5800, 0x5804, 0x5808, 0x580C, une image chacune, en boucle sur ph1 (le vol) ;
  - ph6 : image de flamme retournée (attributs 0x40810103), rebond 8:0207 et C:0501, atterrissage → état 0x1A (relevé) ;
  - ph7-8 : images de chute propres au personnage jusqu'au sol.
  Mesuré : retour au contrôle vers +117 images.
- **Images** : 0x5800-0x580C sont de type 3, palette WH2 0x2E. Ces numéros sont déjà pris dans WHP : il faudra les renuméroter.
- **Portage fait (25/11)** (`tools/build/dm/build_dm.py`, bloc « Réaction flamme ») :
  - États WHP libres de chaque personnage (classe 0, script de remplissage, aucun test dans le code de WHP) : 0xC8 vol en flamme au sol, 0xC9 en l'air, 0xCA et 0xCB rebond puis chute. Classe 12, celle de l'état 0xB8 de WHP (projection en l'air), patchée dans la P1 pour les 19 personnages, avec les pointeurs de scripts.
  - Le vol (phases 0-5 de WH2) atterrit sur 0xCA/0xCB phase 0 au lieu de « même état phase 6 ». L'atterrissage passe dans les deux cas par le changement d'état (WHP 0x15346 → 0x15404) : l'enchaînement est le même.
  - Scripts traduits de ceux de WH2, personnage par personnage (14 personnages communs) : attributs et vitesses repris tels quels ; état de relevé WH2 0x1A → WHP 0x1C et son de chute WH2 0x93 → WHP 0x0C, d'après la paire WH2 0x72 / WHP 0xB8. Images de chute de WH2 vérifiées égales à celles de l'état 0xB8 de WHP. Les 5 personnages propres à WHP prennent le script du personnage 0 de WH2 avec leurs images de chute de l'état 0xB8. Après déduplication : 1 492 octets.
  - Images 0x5800-0x580C de WH2 renumérotées 0xDFFC, 0xDFF8, 0xDFF4, 0xDFF0 (premiers numéros libres de WHP en partant de 0xDFFC). Palette WH2 0x2E en case 53 des palettes DM, soit la palette 0xF5 en combat.
  - Seules les banques 4 et 5 (stades WHP 0x17 et 0x18, les seuls à infliger le coup 0x411) contiennent scripts et images. Les scripts sont en tête de la zone de données, à la même adresse 0x2FB000 dans les deux banques. Les autres banques gardent 0xC6/0xC7 dans la table de réaction : 0x411 n'y survient pas.
  - Mesuré (`tools/mame/flamelog.lua`, Fuuma touché au sol sur 0x17) : mêmes images, même hauteur à chaque image et mêmes changements de phase que WH2 de +1 à +86 (atterrissage +65, relevé +86). Coup en l'air (0xC9 → 0xCB, saut contre le mur) et victime J2 (Johnny, jungle 0x18) également vérifiés, couleurs de la flamme conformes à l'écran. Recul horizontal : −0x100 par image comme WH2 ; sur un essai, la distance totale diffère de WH2 (0x4880 contre 0x5100) parce que le recul ralentit à mi-vol. La cause n'est pas établie ; la caméra ou la position de l'adversaire est probable, mais pas vérifiée.
- **Électrocution de WH2 (coup 0x412, 26/11)** : même mécanisme que la flamme.
  - États WHP 0xCE (sol) et 0xCF (air), derniers états libres pour tous les personnages, avec la classe 12. Les scripts sont ceux de WH2 0x6B/0x7B, traduits en entier : les atterrissages « même état, phase n » restent dans l'état.
  - Images WH2 renumérotées : squelettes 0x5820-0x5854 (un par personnage), nouveaux numéros 0xDFDC-0xDFA8. Ils gardent la palette du personnage : WH2 et WHP rangent les palettes des personnages dans les mêmes cases (0x10 + 2 × personnage), vérifié pour les 14. Étincelles 0x5810-0x581C → 0xDFE0-0xDFEC (palette WH2 0x2F en case 54, palette 0xF6).
  - Objet d'étincelles (commande 0x24 n° 5) : WHP contient la même routine que WH2 (0x3DF8C), jamais appelée par ses scripts. Ses tests d'état (0x6B/0x7B → 0xCE/0xCF) et la base d'images de son script (0x3E088) sont patchés dans la P1.
  - Les 5 personnages propres à WHP n'ont pas de squelette dans WH2 : ils gardent la réaction d'éclair de WHP (pointeurs de 0xCE/0xCF vers leurs scripts 0xBE/0xBF, classe 27).
  - Scripts dans la banque 7 seulement (stade WHP 0x1A), 3 994 octets ; il reste 1 464 octets libres dans la banque.
- **Sons des scripts repris de WH2** : la commande 0x10 de WH2 joue un son WH2 (WH2 0xFD54 → 0xAA26). Elle est reliée à la commande 0xF8 de WHP, libre et absente de tous ses scripts, vers `scr_snd` (b2code.s, point d'entrée fixe 0x2F88F4) puis `snd_wh2`. La table des longueurs de paramètres de WHP (0x15552, lue par le parcours de script 0x16098 au moment d'un coup) doit déclarer ce paramètre : sinon le parcours se décale et le jeu plante (erreur d'adresse, constaté puis corrigé). La flamme passe aussi par cette commande : le son de chute est désormais le 0x93 de WH2 et non plus l'équivalent WHP 0x0C.
- **Mesuré pour l'éclair** (Fuuma touché au sol, contre le mur gauche, comme dans l'essai WH2) : mêmes phases à chaque image de +1 à +149, même hauteur à chaque image, sauf un décalage de −0x80 à +136 dû à la caméra (voir plus bas). Relevé à +149 dans les deux jeux. Sons : alternance WH2 0xAA / 0xC0 retrouvée (avec le préfixe 0x04). À l'écran, squelette et étincelles conformes (captures comparées). Victime J2 (Johnny) : même durée. Elle atterrit plus bas que sa hauteur de départ (0x3F48 contre 0x4800), puis remonte en 20 images pendant le relevé. Coup en l'air (0xCF) non capté.
- **Projections de WH2 par la scie et les pointes (0x413 et 0x410, 26/11)** :
  - États WHP libres 0xB3 (sol) et 0xB7 (air), classe 12. Scripts WH2 traduits : 0x69 (scie au sol) ou 0x73 (pointes au sol), et 0x72 (en l'air, commun aux deux). Le changement d'état final de WH2 (mot marqueur, puis phase:état) devient le format WHP (marqueur, état, phase), et le relevé WH2 0x1A devient WHP 0x1C.
  - Le sens du recul vient de `$605A`, que la commande 8 de WHP lit nativement quand les attributs le demandent (bit 1 de `$60D7`). Le correctif du relais `B2_MOTION` pour l'état 0xA8 ne joue plus dans ces stades.
  - Les deux stades sont dans des banques différentes (3 et 6). Les pointeurs de la P1 visent la même adresse dans les deux banques, chacune y plaçant son propre script (scie ou pointes). Les emplacements sont dans la fin libre de la zone de l'arbitre (0x2FAA20-0x2FAFFF, libre dans toutes les banques), puis en tête de la zone de données (2 102 octets). Il reste 472 octets libres dans la banque 3 et 64 dans la banque 6.
  - Les 5 personnages propres à WHP passent immédiatement à leur réaction native (0xAE, 0xA8 ou 0xB8), faute de place dans la banque 6 : le modèle WH2 avec leurs images demandait 1,2 Ko de plus.
  - Mesuré : scie (Fuuma, WHP R 0x16) et pointes (WH2 0x17 / WHP R 0x19, Johnny dans WH2 et Fuuma dans WHP R) ont la même hauteur à chaque image relevée et les mêmes changements de phase que WH2. Pour les pointes : décollage à +40, sommet 0x58A0 à +56, chute à +76. Seuls les x diffèrent, à cause de la caméra. Une victime de la scie peut être touchée à nouveau en retombant sur la scie (+57), comme avec la réaction WHP.
- **Coups reçus en l'air (26/11)**. Pour les provoquer, la victime est soulevée de 0x800 l'image avant un coup connu (`flamelog.lua`, `POKEF`/`POKEP`/`POKEDY`), dans les deux jeux.
  - Éclair 0xCF (WH2 0x7B) : mêmes phases et même hauteur à chaque image de +73 à +129, relevé à +153 dans les deux jeux.
  - Scie 0xB7 (WH2 0x72) : même hauteur de +19 à +55. Dans WHP R, la victime retombe ensuite sur la scie et est touchée à nouveau.
  - Pointes : dans WH2, la victime soulevée n'est plus touchée, pas de comparaison directe. WHP R utilise le même script WH2 0x72 que la scie, déjà comparé.
- **Écarts de position expliqués : la caméra (26/11)**. Les coordonnées x et y des objets sont relatives à l'écran. Quand la caméra défile, WHP 0x9D90-0x9DCE (même routine que WH2) décale tous les objets de la liste, à raison de 0x80 par pixel. Le sol `$4102` suit aussi la caméra : il descend jusqu'à 0x4200 dans WHP R quand l'autre joueur saute, et jusqu'à 0x4500 dans WH2 pendant le vol de la victime. Les écarts relevés viennent tous de là :
  - recul de la flamme « ralenti » à mi-vol : la caméra défilait de +0x80 par image (écritures en 0x9DC4). Le déplacement propre reste −0x100 par image, comme dans WH2 ;
  - décalage de −0x80 à +136 sur l'éclair : `$4102` passe de 0x4800 à 0x4780 à cette image ;
  - victime J2 « sous le sol » : elle atterrit bien sur `$4102`, abaissé par les sauts de l'autre joueur, puis tout remonte avec la caméra.
  Ces écarts dépendent des positions des deux joueurs, qui ne sont pas les mêmes dans les essais WH2 et WHP R. Ce ne sont pas des défauts du portage.
  - Hors périmètre de cette reprise : le gestionnaire WH2 0x23AAE (palette du personnage remise à partir de la phase 7) n'a pas d'équivalent nécessaire. Dans WHP, `$20` vaut 0 pour un joueur et les images du personnage gardent leur palette.

**Glisse du décor aquatique**. WH2 0x2C5C0 s'applique aux stages 0x12 et 0x1D, qui partagent le même décor. Ils correspondent au stage WHP R 0x15. Le relais de déplacement ajoute une vitesse horizontale par joueur, remise à zéro au chargement. Au sol, la marche accélère de `|vitesse demandée| >> 7` par image. Quand le script demande une vitesse nulle, la glisse freine de `|vitesse courante| >> 5` jusqu'à l'arrêt. Les autres mouvements initialisent la vitesse de glisse à partir de la vitesse WHP bornée à ±0x400. La vitesse du joueur en l'air, en prise ou pendant l'arrêt du combat suit son chemin WHP.

Les routines ont donné les mêmes positions et vitesses horizontales dans **9 984 cas** sur 68000 à entrées de mouvement identiques, pour les deux joueurs, au sol, en l'air et pendant le gel du combat. Deux séquences marche/frein ont comparé 576 mises à jour supplémentaires. Le banc vérifie aussi la remise à zéro au chargement et pendant les prises. Le scénario MAME du stage 0x15 contrôle le démarrage de la glisse. Les contacts entre joueurs qui ajustent la vitesse de glisse dans WH2 0x3620A restent à comparer en match.

**Glisse en match (26/11, `tools/mame/glidelog.lua`)**. J1 marche à droite 40 images puis s'arrête, sur WH2 0x12 et WHP R 0x15. Mêmes valeurs dans les deux jeux, à une image près (moment de l'appui) :
- accélération de 3 par image jusqu'à 0x75-0x78 ;
- freinage de 0xC par 4 images, puis plus doux.
La suite de l'essai n'est pas comparable (l'ordinateur frappe J1 dans WH2).

WH2 0x3620A relève d'un autre cas : le recadrage d'un joueur sorti des murs, appelé par WH2 0x36032/0x3604C. **Correction du 27/11** : `$605B` n'est pas une prise mais l'étourdissement (WH2 0x1F6D2 y copie l'état `$60DB` quand le joueur est touché ; WHP fait de même avec `$6068`, relevé en match). Quand la victime étourdie est repoussée contre le mur, WH2 repousse l'attaquant et remet sa glisse (`$606C`) à sa vitesse demandée (`$606A`) ; WHP (0x4D136) repousse l'attaquant sans toucher à la glisse. Le cas est courant (attaquer un adversaire acculé sur le stage d'eau) : un attaquant qui arrivait en glissant gardait son élan dans WHP R au lieu de prendre sa vitesse demandée. Un relevé de WH2 (`tools/mame/grabwall.lua`, prise de l'ordinateur contre le mur) confirme qu'une vraie prise ne passe pas par 0x3620A (`$605B` à 0) et que la glisse y vaut 0 dans WH2 comme dans WHP R.
- **Porté (27/11)** : P1 0x4D136 → `tst.w $6068(a5) ; beq.s rts ; trap #15 0x4D130 ; rts` (0x4D130 = `add.w d0,2(a0) ; rts` de WHP : hors DM, même effet que l'original). En DM, `B2_REFR` repousse l'attaquant puis, sur le stage 0x15, recopie sa vitesse demandée dans sa glisse. La vitesse demandée (WH2 `$606A`) est notée par `dm_glide` à l'entrée, comme WH2 0x2C5F2/0x2C61E (RAM 0x10EB64, jamais écrite par WHP en combat, remise à 0 par B2_INIT). Le test de WH2 sur `$602E` de l'attaquant (pas de recul pour certaines classes d'état) relève du moteur et n'est pas repris : WHP garde le sien.
- **Vérifié** : point d'arrêt MAME sur `B2_REFR` (17 passages en 1 500 images d'essai sur 0x15, victime étourdie contre le mur gauche, attaquant repoussé) ; 32 scénarios OK, mode normal inchangé.

## Fait : perspective du sol des stages DM (défilement ligne à ligne de WH2) (20/11, 15h)
- **Code** : WH2 0x20924E-0x20950C (initialisation, programmation du timer, modèles de code RAM, calcul de la table, recopie) + tables d'ondulation 0x2099E2-0x209A84, relogés dans la banque (`wh2port.py`) ; appel externe WH2 0x2062BC (attente d'image) supprimé ; tests de `$300F` neutralisés comme pour le panorama.
- **Branchements** : init + premier calcul dans `B2_INIT` (`RASOK` 0x105F0D posé ; remis à 0 par `B2_STAGE`) ; table recalculée et recopiée après la position de caméra (`B2_POSR` autour de WH2 0x2097B8, site WHP 0x16CB0) ; VBL : WHP 0x9266 `jsr 0x9CAA` → TRAP #15 → `B2_VBL` (`jsr 0x10E900` comme WH2 0x2000BC) ; interruption timer : vecteur WHP 0x901E → `tirq` (bloc debug mort 0x4D9F8, 24 octets) : en DM `jmp 0x10EA00`, sinon acquittement WHP inchangé.
- **RAM** : 0x10E900-0x10EA40 et `$540-$7FF(a6)` vérifiés inutilisés par WHP en combat (normal et DM). `$2C2` : bits du timer posés par le code WH2 (0x0890 en DM).
- **Résultat** : joints du sol obliques comme dans WH2 (comparaison WH2 0x13 / WHP R 0x16) ; mode NORMAL inchangé (K.-O., bonus, round 2 vérifiés).
- **Correction** : vie affichée (WH2 0x36468) : le test du drapeau DM WH2 `$4131` (absent de WHP) envoyait vers la branche NORMALE (baisse seulement) → branche DM forcée ; la vie affichée remonte bien après un relevé.

## Fait : premier piège porté — la scie du stage usine (WH2 0x13 / WHP 0x16) (20/11, 14h45)
- **6 banques DM** (2 à 7, P2 = 7 Mo, softlist `maincpu` 0x900000 / `dm-p2` 0x700000) : [0x12,0x1C] [0x13] [0x15] [0x16] [0x17,0x1A] [0x19] (WH2). Banque du stage par table (`banktab`, `B2_STAGE`) au lieu de (id−0x15)/2.
- **Code du piège** : fermeture du gestionnaire WH2 (`trapport.stage`) recopiée et relogée par `wh2port.port_multi` dans la banque du stage (≈1,2 Ko pour la scie : 0x2AB90…, 0x2AFDA, 0x2B09E, 0x2B12A, 0x2C1C8-0x2C334, + WH2 0x20B242 placement sur le sol). Appels WH2 → WHP : 0xD316→0x13102, 0xAA26→son WH2, 0x20410C→`trbox` (WHP 0xAC80 + test WH2 du bord), 0x20B4A2→0xF69C, 0x20B9E0→0xF85C, table d'images 0x295000→0x262800, boîtes 0x260000→table de la banque ; 0x2C692/0x2C71C→`trap_hit` ; non portés (rts) : étincelle 0x2C724, 0x2C794 (cas d'un perso transformé). Gestionnaire appelé par `B2_OBJ` (comme WH2 0x2A080 au début du combat).
- **Images** : type 0 de WH2 converties en type 2 (`trapport.decode0/encode2`), sous leur numéro WH2 (vide dans WHP), palettes ajoutées à celles du stage (0xB2 scie, 0xFE murs).
- **Vérifié** : la scie parcourt le sol, touche le joueur 1 puis le joueur 2 (vie −0x0A, adversaire +0x0A), réaction WHP du perso touché ; mode NORMAL et règle du K.-O. inchangés. Vidéo `whpdm_piege_scie.mp4`.
- **Restant** : stage 0x19 (images 0x2408-0x2418 occupées dans WHP → renumérotation), étincelle d'impact, comparaison fine des positions avec WH2, autres stages (0x12, 0x15, 0x16, 0x17, 0x1A) à valider un par un.

## Fait : pièges de tous les stages DM sauf 0x19, caméra, variantes de ciel (20/11, 19h)
- **Pièges vérifiés en jeu** (coups qui touchent) sur WHP 0x16, 0x17, 0x18, 0x19 (WH2 0x13, 0x15, 0x16, 0x17). Scripts d'images WH2 0xD3C8 → WHP 0x131B4 : marqueur de boucle WH2 0x8xxx → 0xFxxx (format WHP), image vide WH2 0x20 → image vide WHP 0xE57C (sinon erreur d'adresse sur le stage 0x18).
- **Caméra** : murs du côté opposé → aiguillages inversés : WHP 0xF334 → WH2 0x20963C, WHP 0xEF9C → WH2 0x209580.
- **Couche décalée en haut / zones noires** : WH2 appelle 0x2097B8 (X/Y de départ de la couche, modifiés par les lignes du sol) à chaque image → `B2_POS` appelé dans `B2_VBL`.
- **Second stage d'une banque** (0x1B, 0x1C cassés) : l'index panorama/palettes était `$3005 − ID0`, faux quand les ids de la banque ne se suivent pas → comparaison à `ID0` (0 ou 1).
- **Variantes de décor tirées au hasard** (WH2 0x10FF6, absent du portage jusqu'ici) : avant l'initialisation de la couche (WH2 0x209164 = WHP 0xF4CA, site WHP 0x171D8 → TRAP #15 → `B2_LAYI`), WH2 tire la variante dans {1,4,5,4} pour le stage 0x1C (Metal Mesh : nuit/lune, coucher de soleil, jour) et {1,4,1,4} pour le stage 0x16 (camp : nuit, jour), avec la table BIOS 0xC04200 et le compteur d'images `$206` (même variable dans WHP). Recopie exacte. Le « ciel bleu + lune » pris pour un défaut de palette sur 0x1C était la variante 1 : palettes et tuiles étaient justes.
- **Test** : forçage du stage par 0x105F7E = 0xA5 / 0x105F7F = id WHP (`tools/mame/stg.lua`, `var.lua`, comparaison `cmpst.sh <stage WH2> <stage WHP>`).
- **Non-régression** : mode NORMAL (K.-O., bonus) et compte DM 1→5 + BANG! + relevé inchangés.
- **Restant** : pièges du stage 0x19 WH2 (WHP 0x1A, images 0x2408-0x2418 occupées dans WHP → renumérotation), étincelle d'impact (0x2C724), compagnon de l'arbitre (type 0), fin de combat WH2 (bras levé de l'arbitre), introduction DM, musique, IA DM.

## Fait : pièges du stage WH2 0x19 (éclair) et intro « DEATH MATCH » de WH2 (20/11, 20h)
- **Pièges du stage WH2 0x19 / WHP 0x1A** (éclair qui sort du sol, sons 0xAA/0xA3) : les images WH2 0x2408-0x2418 sont occupées dans WHP → tout le jeu d'images du piège est décalé (premier décalage libre trouvé : +0x34, soit 0x243C-0x24CC) ; bases des scripts 0xD316 et immédiats `cmpi.w/move.w #image,$8(aX)` corrigés, boîtes et table d'images construites aux nouveaux numéros. Coup vérifié en jeu (réaction WHP du perso touché). Les « pièges » des stages WH2 0x12 et 0x1A sont des objets fixes de premier plan (piliers, poteau) : portés, pas de coup. Le stage 0x1C n'a pas de gestionnaire (WH2 0x2A194).
- **Intro du combat DM** : WHP affiche « ROUND n » (0x1D3B6) puis « FIGHT » (0x1D4EA) depuis 0x1D1BC ; en DM ces deux appels passent par un relais P1 (`h_rf`, place libre de `palhelp`, TRAP #15) vers `B2_INTRO`, qui lance le code WH2 de l'intro DM relogé dans la banque (WH2 0x1A19A contrôleur + 0x1A8CC-0x1AB7C lettres, fermeture de 1,6 Ko ; appels WH2 → WHP : 0xD426→0x13218 mouvement, 0xDCB6/0xDCCC→0x13AB0/0x13AC6 fondu, 0x20BA48→0xF8C6, 0xAA26→son WH2). Lettres D-E-A-T-H M-A-T-C-H qui arrivent de tous côtés avec la voix, puis éclatent pendant que « FIGHT! » apparaît en fondu ; la fin de FIGHT! libère le combat (`$4120`) comme dans WH2.
- **Palette de FIGHT!** : `$20` d'un objet = palette imposée dans les deux jeux ; WH2 met 8 (sa palette 8) → remplacé par 0xF3 (palette 8 de WH2 chargée en DM).
- **Calage** : les entrées des persos WHP sont conservées (hors DM) ; le contrôleur WHP (0x1D1C6) dure 0xE0 images, l'intro WH2 0x78 → départ retardé de 0x60 images : le combat démarre 11 images avant la fin du contrôleur WHP. `$6072` des deux persos posé comme le faisait 0x1D3E0.
- **Non-régression** : mode NORMAL (ROUND 1 / FIGHT de WHP, K.-O., bonus) inchangé ; compte DM et pièges inchangés.

## Fait : fin de combat DM de WH2 — texte de résultat et bonus (20/11, 22h)
- **Ce qui était déjà fidèle** : l'arbitre porté désigne le vainqueur à la fin du compte (son état 5, posé par son propre code quand il annonce 10), comme dans WH2.
- **Texte de résultat** : site WHP 0x11DE2 (état 2 : `jsr 0x120E0(pc) ; bpl.w`) → `TRAP #15 0x120E0 ; bpl.s rts`. En DM, `B2_RES` : minuterie WHP 0x120E0, puis vainqueur calculé par une copie de WHP 0x12104-0x12231 (mêmes variables `$4130/$4131/$3058/$4122-$4123`, compteurs WHP intacts) **sans son texte**, puis WH2 0xC926 relogé (0xC926-0xC9D8 + lettres 0x1AB7C-0x1B4D8) : « YOU LOSE » si l'ordinateur gagne, « 1P WIN » / « 2P WIN » (et variantes PERFECT) si un humain gagne, « DRAW GAME ». Variables : `$4123` de WH2 (type de résultat) → 0x105F71 (dans WHP `$4123` compte les victoires) ; drapeau « ordinateur » WH2 `$602F` → WHP `$600B` ; fin du texte WH2 `$4162` → `$3055` (attendu par l'état 4 de WHP) ; la routine WH2 0x1CBD6 (tableau des rounds `$42F0`) et la recherche d'objet 0x1B10E (cadres WH2) sont neutralisées. Suite WHP conservée (poses de victoire 0x129E6, état 3) ; délai de l'état 3 porté à 0x5E images (WH2 attend la fin du texte avant le bonus).
- **Bonus** : site WHP 0x11E3A (`clr $3056 ; jsr 0x12ADA(pc)`) → `TRAP #15 th_bon` (relais P1 dans le bloc `.sc`). En DM, `B2_BON` crée un objet qui appelle à chaque image WH2 0xCAC0 relogé (comme l'état 4 de WH2) : « NO BONUS » quand l'ordinateur gagne, sinon « ROUND BONUS » LIFE / TIME / TOTAL avec décompte et ajout au score, puis les 0x80 images de l'état 5 de WH2, et pose `$3056`. Variables : `$41DC/$41DD` de WH2 → 0x105F72-73 (WHP réécrit `$41DC` entre ses états 4 et 5) ; `$4131` (drapeau DM de WH2) → DMACT ; minuterie `$4108` → DMTIME ; score `$6010` → WHP `$6800` ; impression texte 0xDFEE/0xE020 → WHP 0x13E20/0x13EC0 ; addition/soustraction BCD → WHP 0x953A/0x955E ; conversion 0xDEAC portée. Vérifié côte à côte avec WH2 (même mise en page, même police).
- **Défaut corrigé (antérieur)** : au **temps écoulé** en DM, le jeu se figeait. WHP efface le mot `$6A06(a6)` = 0x10EA06 au temps écoulé ; or c'est là que le code d'interruption ligne à ligne de WH2 était recopié (0x10EA00) : l'acquittement de l'interruption devenait une écriture ailleurs → interruptions en boucle. Code déplacé en 0x10EA80 (relevé des écritures RAM de WHP : 0x10EA26-0x10ECFF jamais écrit en combat). Le temps écoulé termine maintenant le combat (texte et bonus WH2).
- **Écart restant (temps écoulé)** : dans WH2, les deux joueurs regagnent leur coin et l'arbitre lève le drapeau du côté du vainqueur (`$4146` = 2 puis 3, état 4 de l'arbitre) ; ce déplacement est fait par le code des personnages de WH2, absent de WHP → non porté.
- **Non-régression** : mode NORMAL (texte et bonus WHP), compte DM, pièges, intro DM inchangés.

## Fait : étincelle d'impact des pièges, niveau de l'ordinateur pour se relever (20/11, 22h)
- **Étincelle** (WH2 0x2C724, appelée par les pièges des stages WH2 0x13 et 0x17) : objet de la réserve des effets (WH2 0x20B92E = WHP 0xF7A8, même rôle : 66 / 151 appels), script d'images 0x59C4-0x59D0 (étoile jaune, éclat blanc, éclaboussure rouge), placé d'après la hauteur de l'image du joueur touché. Images libres dans WHP, palette WH2 0x35 chargée en 0xF4 (emplacement 52 ; seules écritures relevées en combat : l'effacement des palettes et notre chargement). Point d'entrée fixe 0x2F88F0. Vérifié à côté de WH2 (stage des pointes) : identique. 0x2C794 (effet sur certaines images de persos WH2) reste neutralisé : propre aux personnages de WH2.
- **Niveau de l'ordinateur pour se relever** : WH2 prend le nombre d'adversaires battus (`$413C`, bits des combats faits ; niveau = max(1, nombre)) ; équivalent WHP trouvé par comparaison de la RAM entre deux combats gagnés : `$6216` (+1 en 0x11F84 à chaque victoire, comparé à 10/11/12 pour les boss). Le relevé de l'ordinateur utilise maintenant max(1, `$6216`).

## Fait : compagnon de l'arbitre, sons WH2 en double (20/11, 22h30)
- **Compagnon de l'arbitre** (WH2 0x4F936, stage WH2 0x12 / WHP 0x15) : ronds dans l'eau aux pieds de l'arbitre (13 images 0x2900-0x2934, type 0). Images converties en type 2 avec les palettes du stage (comme les pièges), libres dans WHP ; test du stage WH2 0x12 → id WHP 0x15 (0x1D absent). Vérifié à côté de WH2.
- **Voix FIGHT! répétée** : les 6 lettres de FIGHT! demandent 0xFC puis 0xDB à la même image. La file son de WH2 ignore une demande identique à la précédente dans la même image ; chez nous chaque son WH2 passe en deux octets (préfixe 0x04), ce qui cassait ce filtre (18 commandes, voix relancée 6 fois). `snd_wh2` retient maintenant les deux derniers sons WH2 de l'image : la voix part une fois.
- **Musique** : non portée. La musique WH2 (commandes de type 0x40) est ignorée par l'extension Z80 ; les stages DM jouent la musique choisie par WHP. Le portage demande le séquenceur musical de WH2 côté Z80 (gros chantier, à part).

## Fait : IA DM, coin neutre pendant le compte, temps écoulé de WH2 (21/11, 0h30)
- **Ce que fait l'IA de WH2 en DM** (relevé des 140 tests du drapeau DM dans la zone haute de WH2, 0x210000-0x227000 : un même gabarit recopié pour chaque perso) : (1) dans la routine d'errance, marche à droite seulement si x < 0x8000, à gauche si x >= 0x6000, saut à droite si x < 0x7000, à gauche si x >= 0x7000 (mêmes seuils pour tous) ; (2) dans deux modes de l'IA, riposte pendant l'étourdissement (`$6045` = 8 ou 1), et délai différent ; (3) un mode qui appuie une fois sur D. (2) et (3) dépendent des modes de l'IA de WH2, que WHP a remplacée (IA à motifs, WHP 0x201C36, variables `$6400-$647F` du joueur) : **non portés**.
- **Errance (1), adaptée** : WHP n'a pas de routine d'errance ; ses motifs « déplacement pur » (aucun coup, aucun bouton : marcher / sauter en avant ou en arrière) en sont l'équivalent. En DM, l'étape de motif (WHP 0x201CA8, dans la copie de la zone haute des banques DM, donc DM seulement) passe par `B2_AIF` : seuils de WH2 appliqués à l'entrée absolue ; bloqué → pas d'entrée pour l'étape. Vérifié : avant, l'ordinateur allait jusqu'aux murs (0x5400 / 0xCC00) en errant ; après, ces déplacements sont refusés au-delà des seuils.
- **Coin neutre pendant le compte** (WH2 0x1FCA8, retiré de WHP — WHP 0x2D042 appelle l'IA puis enchaîne) : le vecteur IA 0x200000 des banques DM pointe sur `B2_PIN` (IA WHP puis déplacements imposés). C46 = 1 : le joueur debout saute vers le coin opposé au joueur à terre, puis C46 = 0 (WH2 : puis état 0x12 ; ici le perso reste debout). Vérifié : saut au coin au début du compte, comme dans WH2 ; la routine est la même, le nombre de sauts ne dépend que de la distance (voir « Fait : séries de victoires »).
- **Temps écoulé** (WH2 0xC33A) : `B2_RES` : temps écoulé sans K.-O. → C46 = 2, chacun marche vers son coin ; quand P1 x <= `$4104`+0x800 et P2 x >= `$4106`-0x800 : vainqueur et texte, C46 = 3 (l'arbitre lève le **drapeau** du côté du vainqueur), 0x40 images, poses. WHP coupe l'entrée de l'ordinateur pendant `$4120` (WHP 0x3A822) : relais P1 `th_cin` (TRAP #15) → `B2_CIN` laisse passer l'entrée quand C46 = 1 ou 2. Vérifié : l'ordinateur rejoint son coin, drapeau, 1P WIN, ROUND BONUS.
- **Non-régression** : mode NORMAL, compte DM et relevé, intro.

## Relevé : riposte et bouton D de l'IA DM de WH2 (25/11)
Les 56 tests du drapeau DM (`$4131`) de la zone haute de WH2 forment 8 gabarits identiques de 7 tests (un par module d'IA, 0x2108AE, 0x217EA2, 0x21A4A2, 0x21CA72, 0x21F022, 0x221598, 0x223B3C, 0x2260E8). Quatre tests concernent l'errance (seuils 0x8000 / 0x6000 pour la marche, 0x7000 pour le saut) : portés le 21/11. Les trois autres :
- **Riposte pendant l'étourdissement** (gabarit +0, avec la routine 0x210858 de WH2). Conditions : mode d'IA 5, sous-mode autre que 0x10 / 0x11, compteur `$6045` du personnage de l'ordinateur non nul. Mesuré sous MAME : `$6045` décompte de 9 à 1 après un coup reçu. L'ordinateur riposte quand `$6045` vaut 8 ou 1. Effets du DM :
  - les sous-modes 2 et 0x17 ripostent aussi, ce qu'ils ne font pas en mode normal ;
  - le délai qui suit (`$6(a3)`) reprend le compte en cours (`$4(a3)`), au lieu de 0x10 en mode normal.
  Le coup est tiré dans une table par sous-mode et par niveau d'ordinateur (WH2 0x210966). Niveaux 0-1 : coups ordinaires. Niveaux 2-4 : toujours l'action 46.
- **Action 46** (gabarit +0xCC6, WH2 0x211574) : en DM, appui sur D (`$6000` = 0x80), sinon rien. Mesuré avec le niveau forcé à 2 : l'ordinateur (joueur 2) appuie sur D quand `$6045` vaut 8 ou 1. **Effet de D dans WH2 non établi** : une comparaison avec et sans l'appui n'a montré aucune différence, mais la neutralisation n'est pas prouvée efficace. Essai non concluant.
- **Portée** : ni la riposte ni l'action 46 ne concernent les murs ou les pièges. La décision de Nicolas (IA de WHP conservée, logique DM de WH2 face aux pièges et aux murs ajoutée) ne les couvre pas. De plus, WHP n'a ni ces sous-modes ni ces tables de niveaux (IA à motifs, 0x201C36). Une transposition supposerait de choisir des équivalents qui n'existent pas dans WHP. **Décision de Nicolas (25/11) : hors périmètre, non portés.**

## Fait : séries de victoires à deux joueurs, sauts vers le coin mesurés (24/11)
- **Choix du stage à deux joueurs** (WH2 0xAD92) : WH2 prend le personnage du joueur qui n'a pas de série de victoires (`$6069` de chaque joueur) ; sans série ou série du seul joueur 1 : joueur 2 ; série du seul joueur 2 : joueur 1 ; deux séries : WH2 ne change pas le stage (ici : joueur 2, cas qui ne se présente pas). Un joueur absent (`$3408`) perd sa série au choix du stage (WH2 0xAC84). 1 joueur : inchangé (adversaire ordinateur).
- **Séries** : WHP n'a pas `$6069` ; deux octets libres de la RAM DM (0x105F4F joueur 1, 0x105F6F joueur 2, derrière les tampons des barres). `streakup` (après `RESWIN`, donc au K.-O. comme au temps écoulé) : gagnant +1 (saturé à 0xFF), perdant 0, égalité sans effet — comme WH2 0xC9F8 / 0xCA48, d'après `$4130` (1 = joueur 1 perdant, 2 = joueur 2 perdant).
- **Vérifié sous MAME** (`verify_series.lua`, 3 scénarios de `test_modes.py --series`) : personnages 1 et 6 → sans série stage 0x18 (joueur 2), série du joueur 2 imposée → stage 0x19 (joueur 1) ; K.-O. du joueur 1 → séries 00/01 à la fin du compte.
- **Sauts vers le coin** : l'écart noté plus haut (« WH2 enchaîne plusieurs sauts, WHP R un seul ») venait de la géométrie de l'essai, pas du code. Mesuré avec le joueur à terre au coin gauche (`corner3.lua`) : WHP R fait deux sauts, de 0x7880 à 0xA71F puis jusqu'à 0xCC00, comme WH2 (`corner2.lua`, deux sauts de 0x6F80 à 0xC800). Un seul saut apparaît seulement quand le coin est à moins d'un saut. Reste non porté : l'état 0x12 de WH2 à l'arrivée (0x23C56).

**Pose d'arrivée au coin (26/11)**. Dans WH2, à l'arrivée au coin, l'état 0x12 (WH2 0x1FD70) prend le relais : la réception du saut est coupée et le personnage prend aussitôt une pose propre à chacun (Fuuma : 0x84C-0x85C ; Johnny : 0x3C00 puis 0x3ECC-0x3EDC…). Son gestionnaire (WH2 0x2580E) efface les vitesses et les déplacements imposés, puis enchaîne sur la garde. WHP R jouait la réception (état 0x18, environ 15 images) puis la garde WHP (état 4).
- **Porté** : état libre WHP 0x17 avec le script WH2 0x12 de chaque personnage, traduit. Les images ont les mêmes numéros dans WHP, vérifié pour les personnages 1 à 13. Le personnage 0 (Hanzou) fait exception : ses images de pose 0x5D8-0x5E0 sont absentes de WHP. Lui et les 5 personnages propres à WHP gardent la garde WHP (pointeur vers leur état 4).
- **À l'arrivée** (`B2_PIN`) : effacement de `$6000/$6001`, `$C`, `$10`, puis état 0x17 par WHP 0x38778, comme WH2 0x23C56.
- **Gestionnaire** : celui de l'état WHP 0 (0x348C4), qui garde la pose tant que le combat est arrêté (`$4120`). Celui de la garde (classe 1) repassait aussitôt à l'état 4. Dès que le compte se termine (`CNT` ≠ 0xFE), `B2_PIN` remet la garde WHP (état 4) : sans cela, la pose de victoire (état 0x24) n'était jamais lancée. C'était une régression constatée puis corrigée : victoire à +480/+500, comme avant le portage.
- **Place** : les 686 octets de scripts sont dans les cases de palettes DM 24-47, inutilisées (24 palettes au plus par stage, désormais vérifié à la construction). Même adresse dans toutes les banques.
- **Mesuré** (Fuuma, `corner3.lua`) : pose 0x84C-0x85C dès l'arrivée, comme WH2. Relevé avant la fin du compte (`tools/mame/corner_getup.lua`, stage 0x1C, Mudman au tapis contre l'ordinateur Johnny) : l'ordinateur prend la pose 0x17 au coin (image 3500). J1 se relève avec 0x3C de vie, comme dans WH2. Dès la reprise (`$4120` = 0), l'ordinateur quitte la pose par la garde et rejoue normalement : saut à 3570, attaque à 4010.

## IA près des murs et des pièges : relevé (27/11)

Banc `tools/mame/aiwall.lua` :
- J1 ne joue pas : il reste à gauche (côté L), ou marche jusqu'au mur droit puis s'arrête (côté R) ;
- le personnage de l'ordinateur est imposé (`$6104`, vérifié par la base `$64` dans les deux jeux) ;
- 2 400 images mesurées à partir du vrai début du combat : premier passage de `$4120` de non nul à 0, en combat
  (WH2 vers l'image 2 073-2 132, WHP R vers 2 611) ;
- seules comptent les images de combat en cours (`$4120` = 0).

La première version du banc, celle du premier rapport, se calait sur une image fixe. Dans WHP R, la mesure et la
marche de J1 commençaient pendant l'intro du round : J1 n'atteignait pas le mur droit. Les chiffres ci-dessous
viennent de la version corrigée.

Campagne de 130 combats, des deux côtés :
- WHP R : les 19 personnages sur le stage 0x19 (pointes aux deux murs), 5 personnages sur 0x16, 0x17, 0x18 et 0x1A ;
- WH2 : les 14 personnages communs sur 0x19, 3 personnages (1, 6 et 12) sur les autres stages.


**Correction (27/11, nuit) : coordonnées d'écran.** La position `$2` des joueurs est relative à la caméra : 0x5400 et
0xCC00 sont les bords de l'écran (bornes `$4104`), pas les murs du décor. Vérifié en 2 joueurs : J2 immobile passe de
0xBC00 à 0xCC00 quand J1 recule et que la caméra défile, dans WHP d'origine comme dans WHP R. Ci-dessous, « près du
mur » se lit donc « près du bord de l'écran » ; ce bord n'est un mur du décor (et ses pièges) que si la caméra est en
butée. La comparaison WH2 / WHP R reste à mesure égale (même moteur, même coordonnée). Les coups de piège, eux, sont
comptés directement.

- **La règle de WH2 s'applique à tous les personnages.** Points d'arrêt sur `B2_AIF` (stage 0x19, J1 à gauche) :
  49 à 208 étapes de déplacement filtrées par combat, de 5 à 11 refusées, personnages propres à WHP compris.
  Exception : le personnage 17 n'en a eu aucune de refusée dans cet essai, sur 133 étapes filtrées.
- **Stage 0x19, 14 personnages communs : proche de WH2.** Part des images près d'un mur (x < 0x6000 ou x ≥ 0xC000) :
  - J1 à gauche : WH2 5,9 % / 11,3 %, WHP R 6,3 % / 9,0 % ;
  - J1 à droite : WH2 8,2 % / 5,8 %, WHP R 4,5 % / 8,8 % ;
  - coups de piège reçus par l'ordinateur : un peu plus nombreux dans WHP R (0,47 contre 0,28 pour 1 000 images à
    gauche, 0,89 contre 0,51 à droite) ;
  - coups de piège reçus par J1 immobile : 5,7 à 6,8 pour 1 000 images dans les deux jeux.
- **Autres stages (personnages 1, 6 et 12) : l'ordinateur de WHP R reste plus souvent près du mur gauche.**
  - Part des images près du mur gauche : 24 % (J1 à gauche) et 18 % (J1 à droite), contre 7,5 % et 4,2 % dans WH2.
    L'ordinateur de WH2 penche plutôt à droite (15,4 % et 11,5 %).
  - Coups de piège reçus par l'ordinateur : 1,37 contre 0,99 pour 1 000 images (J1 à gauche), 1,03 contre 0,94
    (J1 à droite).
  La cause tient à la règle de WH2 elle-même, appliquée à une IA qui recule plus que celle de WH2 :
  - les seuils de WH2 ne sont pas symétriques : marche à gauche permise jusqu'à x = 0x6000, saut à gauche permis
    dès x ≥ 0x7000, mais marche à droite refusée dès x ≥ 0x8000 ;
  - les motifs de WHP contiennent plus de reculs que l'errance de WH2.
  Ce n'est pas une erreur de portage (seuils identiques à WH2 0x210D9C-0x210E72). Changer cela voudrait dire inventer
  une règle que WH2 n'a pas.
- **L'ordinateur de WHP R est bien moins meurtrier.**
  - WH2 met J1 immobile au compte dans les 52 essais comparables, en 950 à 1 120 images (médiane).
  - WHP R n'y arrive que dans 29 essais sur 52 en 2 400 images. Quand il y arrive, il lui faut 1 550 à 2 020 images
    (médiane).
  Cela vient de l'IA et des dégâts de WHP, ramenés à la vie DM (×0x77/0xC0) : c'est l'équilibre de WHP, gardé selon
  la règle « le reste fidèle à WHP ».
- **Limite** : l'IA tire au hasard et chaque cas n'a qu'un combat. Ce sont des tendances, pas des valeurs précises.

## Musique WH2 des stages DM : portée (25/11)

Avant ce portage, un combat DM de WHP R était **sans musique**. WHP envoie la musique du stage par 0x10EFC (site 0x101FE, début du round) : `fc` + une valeur lue dans une table indexée par `$3005`. Pour les stages DM, cette valeur est 0xFF, d'où `fc ff` (tous les sons arrêtés).

**Pistes de WH2** (relevé des commandes 0x320000 en combat DM, 8 stages forcés) : `fc 28` (stages WH2 0x12, 0x16, 0x1A = WHP 0x15, 0x18, 0x1B), `fc 1D` (0x13, 0x17 = WHP 0x16, 0x19), `fc 50` (0x15, 0x19 = WHP 0x17, 0x1A), `fc 16` (0x1C = WHP 0x1C). Quatre pistes en tout. Sans l'octet de piste, plus aucune note (vérifié par blocage sélectif) ; le reste de la séquence de début de combat de WH2 (`db`, `16`, `87`, `1B B5`) sert aux voix et aux effets.

**Pourquoi un rejeu.** Le pilote Z80 de WH2 n'a que 10 % d'octets communs avec celui de WHP : WHP ne sait pas lire les séquences de WH2. WHP R rejoue donc les écritures YM2610 que le pilote de WH2 produit pour chaque piste.

**Relevé** (`tools/mame/wh2_music.lua`, lancé par `prepare_captures.sh`, 300 s par piste, environ 30 s de calcul chacune) : WH2 est mené jusqu'à un combat DM ; l'octet de piste envoyé au Z80 est remplacé par la piste voulue, puis toute autre commande son est bloquée. La musique joue seule et ses écritures YM2610 sont notées. Rien de ces relevés n'entre dans le dépôt : ils restent dans le dossier de travail.

**Conversion** (`tools/build/build_music.py`, appelé par `build_snd.py`) :
- **Tics.** Le pilote de WH2 joue sa musique sous les interruptions des timers A (tempo) et B (16 ms fixes). Toutes les écritures entre deux acquittements du timer A forment un tic. Une écriture faite sous le timer B part au tic A suivant (écart inférieur à une période A, 4 à 6 ms), dans le même ordre. Mesuré : les notes d'un tic B tombent exactement sur la grille des notes A.
- **Boucle.** La période se choisit sur les notes (clés FM, déclenchements ADPCM), à un tic près, car les enveloppes et vibratos cadencés par le timer B tombent d'un passage à l'autre dans des tics voisins. Résultat : `1D` intro 2 311 tics + boucle 6 912 (33,2 s) ; `28` boucle 16 129 (98,7 s) ; `50` boucle 13 057 (52,9 s) ; `16` intro 2 386 + boucle 11 137 (environ 55,7 s, avec deux changements de tempo : timer A 0x2FF puis 0x2EA). Concordance des notes entre passages successifs : 0,995 à 0,999. Le retour de boucle se fait dans un silence de 4 tics.
- **Filtrage.** Acquittements, timer B, SSG et prédiviseurs restent ceux de WHP. Les canaux ADPCM-A 3 à 5 (effets de WHP) sont retirés. Le timer A (0x24/0x25) est rejoué : WHP prend la cadence de la piste.
- **Échantillons.** Les adresses ADPCM-A/B de WH2 sont réécrites à chaque déclenchement vers une copie dans l'espace V de WHP : 69 plages recopiées en V4 (0xCA500-0x126800), 3 déjà présentes.
- **Encodage.** 2 octets par écriture, fin de tic, attente de n tics, banque suivante, retour de boucle (format en tête de `build_music.py`). Une écriture qui ne change pas la valeur d'un registre est retirée, sauf pour les clés, commandes ADPCM, drapeaux, timer A, fréquences FM (verrou partagé A4-AE) et adresses d'échantillons. Total : 121 339 octets pour les quatre pistes.

**M1 de 256 Ko.** MAME ne banque que les 256 premiers Ko de la M1 (masque `0x3FFFF` dans `audio_cpu_banking_init`) : un premier essai avec une M1 de 512 Ko lisait le début du pilote pour la piste placée au-delà de 0x40000. Disposition : 0x20000-0x217FF banque 8 (extension, tables, moteur), 0x21800-0x3FFFF flux (122 880 octets disponibles).

**Moteur Z80** (`src/z80/rp.asm`, banque 8 exécutée dans la fenêtre 0x8000 ; flux lu par la fenêtre 0xC000, port 0x0A ; RAM FD40-FDDF, `src/z80/rpram.inc`) :
- **Cadence.** L'interruption du timer A (0x0E25) compte aussi pour le rejeu. La boucle principale (0x0156) traite, après la musique de WHP, autant de tics que de débordements.
- **Départ.** Le 68000 envoie en DM, à la place de `fc ff`, `fc` + préfixe 0x04 + piste (`B2_STGMUS`, TRAP #15 sur 0x101FE, même condition `$4121` = 1 que WHP). L'extension reconnaît l'entrée 0x40 de la table alternative de WH2, arrête la musique de WHP par 0x0C86 (comme son propre départ de musique, effets conservés) et lance la piste. Le `ff` de WH2 n'est pas repris : il couperait les voix en cours. La musique VS de WHP (`fc 1b`) reste celle de WHP.
- **Fin.** Une musique de WHP qui part (0x048F) ou la commande FF arrête le rejeu (notes FM relâchées, ADPCM-B arrêté, ADPCM-A 0-2 coupés).
- **Partage avec les effets de WHP.** Le pilote WHP met à 8 l'octet +11h de la structure « musique » d'un canal quand un effet le prend, et le rétablit à la fin de l'effet. Structures : FM1 F980, FM2 F9C0, FM5 F900, FM6 F940, ADPCM-A n FA00+40h·n, ADPCM-B FB80. Tant qu'un canal est pris, le rejeu n'y écrit pas mais tient une ombre à jour. Quand le canal est rendu, l'ombre est réécrite : 30 registres d'instrument FM, volumes ADPCM-A, réglages ADPCM-B.

**Vérifié sous MAME :**
- **Notes.** `tools/analyse/compare_music.py` compare 102 s de combat DM par piste (vies bloquées) au relevé de WH2. Résultat : 2 735/2 735 événements de note pour `1D`, 2 058/2 058 pour `28`, 2 154/2 154 pour `50`, 3 024/3 024 pour `16`, tous à moins de 6 ms, coutures de boucle comprises. Après une couture, le rejeu peut garder un tic d'écart avec le relevé de WH2 : la période de WH2 elle-même varie d'un tic quand la piste change de tempo.
- **Cadence.** Timer A 4,806 ms (`1D`) et 4,626 ms (début de `16`), comme WH2.
- **Niveau.** Musique seule, piste `16`, 32 s : −23,50 dB contre −23,56 dB dans WH2 (moins de 0,15 dB d'écart par tranche de 5 s), enveloppes corrélées à 0,966.
- **Partage des canaux.** Test forcé (FM1 et ADPCM-A 1 marqués pris pendant 5 s) : aucune écriture du rejeu sur ces canaux, les autres continuent (458 écritures), puis l'instrument FM1 et le volume ADPCM-A 1 sont rétablis à la sortie. Dans les combats mesurés, les effets de WHP n'ont utilisé que les canaux ADPCM-A 3 à 5 : le cas réel n'est pas encore observé.

**Partage des canaux : balayage complet (26/11).** En combat DM (stage 0x15, piste 28 en cours), j'ai envoyé chaque commande puis relevé l'octet +11h des structures de canal pendant 22 images.
- **Effets de WHP 0x01-0xEF** : aucun ne prend un canal FM, ADPCM-A 0-2 ou ADPCM-B. Ils n'utilisent que les ADPCM-A 3-5, déjà retirés de la musique.
- **Effets WH2 par le préfixe 0x04** : seul 0x4F prend l'ADPCM-A 0. Il passe par la machinerie d'effets de WHP sans poser le drapeau de partage : le rejeu réécrit l'ADPCM-A 0 au déclenchement suivant de la piste (+23 images) et coupe l'effet.
- **Ce cas ne se produit pas en jeu.** Le son WH2 0x4F n'apparaît nulle part dans le code ni dans les scripts de WH2. Il n'a été envoyé dans aucun combat DM relevé : 8 stages forcés avec pièges, sons WH2 vus ee, ec, e2, piste, db, be, 93, a4, b7, aa, c0, a3. Le partage n'a donc pas de cas réel. Le test forcé reste la seule vérification du mécanisme.
- **Banc de test.** `test_modes.py --music` : `music_16`, `music_1c`, `music_normal`. Le mode NORMAL ne lance jamais le rejeu.

**Limites et points ouverts :**
- **Commande F2 de WHP.** Elle sauvegarde l'état de la musique en FBC0-FDFF, zone où vivent l'extension (FC00) et le rejeu (FD40). Elle n'est jamais envoyée dans les parcours relevés, mais WHP a un envoi de F2 à 0xFE7C : risque déjà présent pour la banque de sons WH2. **Précisé le 26/11.** 0xFE7C est le seul envoi de F2 de WHP, et F3 (restauration) n'est jamais envoyé.
- 0xFE68 est atteint depuis la boucle de démonstration (0xFBF4-0xFC6E, `USER_MODE` = 1) quand `$3408` signale un départ, au passage `USER_MODE` = 2.
- Sur AES (la cible), le départ d'une partie pendant la démonstration ne passe pas par là. Essai : démonstration jusqu'à l'image 3000, puis Start ; `USER_MODE` passe de 1 à 2, aucun F2 envoyé, l'extension en FC00 reste intacte jusqu'à l'image 9000.
- Le risque ne concerne donc qu'un départ par crédit en mode MVS, hors cible. Non corrigé : neutraliser F2 changerait WHP pour un cas qui ne se produit pas sur la cible.
- **Registres communs.** Le niveau total ADPCM-A (0x01) et le LFO (0x22) sont écrits par le rejeu : ils valent aussi pour les effets de WHP.
- **Écoute.** Nicolas a écouté les extraits du stage 0x1C (WH2 d'origine, WHP R musique seule, WHP R en combat avec voix et coups) le 25/11 : conforme. Pas encore de partie complète écoutée en jeu sous MAME.

## Banc des décors et corrections (26/11)

Banc `tools/mame/bgcheck.lua` (WH2 ou WHP R, stage forcé) : J1 va au mur gauche puis au mur droit en sautant.
Il classe chaque écriture du registre X du sol (SCB4 0x8400-0x85FF) en « base » ou « ligne » (code de l'interruption en
RAM), compte les défauts A (écriture « ligne » moins de 120 lignes après une écriture « base » de la même adresse : haut
de l'image décalé) et C (sprites de décor 1-99 modifiés alors que couches et caméra sont immobiles), et relève VRAM,
positions des couches et capture à trois points de contrôle. `tools/analyse/bgcompare.py` compare ces relevés à ceux de
WH2, emplacement par emplacement. `test_modes.py --background` (inclus dans `--all`) en fait 8 scénarios `decor_15`…`decor_1c`.

Trois défauts trouvés et corrigés :

1. **Haut de l'image décalé une image sur deux** (usine : pneus ↔ caisses). Course entre l'interruption ligne à ligne
   et le X de départ écrit par B2_VBL : B2_POS était appelé avant la reprogrammation du timer (0x10E900), interruptions
   ouvertes ; une interruption en retard de l'image précédente écrasait le X de départ. Correction : interruptions
   masquées, timer reprogrammé, interruption en attente acquittée, puis B2_POS (ordre de WH2). Défaut A : 606 → 0.
2. **Trapèze noir sur le sol** contre un mur (stages 0x17, 0x19, 0x1B). Les objets des pièges sont dessinés par WHP dans
   un pool d'emplacements de sprites (allocateur 0xF5C4, base 0x107204 = 0x48 lue en ROM 0x170BC). Les décors WH2
   occupent 1-21 et 50-81 : à partir de 72, les objets coupaient la chaîne de sprites du sol. En DM, B2_INIT met la base
   à 0x52 : 82-99 est libre dans WH2, au-dessus du décor et sous les personnages (100+), comme les objets de WH2
   (100-109, sous les personnages 150+). Le banc vérifie que le pool reste sous 100 (maximum mesuré : 91).
3. **Ville immobile dans la cage** (0x1C). WH2 a un effet de décor par stage (WH2 0x1109C, type `$3032` lu en
   0x1058C[stage]) ; seule la cage en a un parmi les stages DM : type 1, la couche a6+8 descend d'une ligne par image
   (période 336 lignes, ascenseur), WH2 0x208C3C. WHP a la même routine en 0xEFA2 (identique octet pour octet, sauf le
   drapeau `$301C(a5)` au lieu de `$3030(a6)`, nul dans WH2 pour ce stage, mis à 1 ici par WHP → forcé à 0 pendant
   l'appel) et le même répartiteur par image (WHP 0x17258, table 0x17268 indexée par `$3005`) : l'entrée 0x1C (0x172D8,
   P1) vise B2_CAGE. Mesuré : 0x3C lignes par 60 images, rebouclage à 0x150, comme WH2 ; rangées de la ville
   correctement redessinées au fil du défilement.

Revérification du 26/11 au soir (combat complet par stage, allers-retours entre les murs) :

4. **Piliers de l'entrepôt (WH2 0x12) et chaînes de l'usine (WH2 0x13) coupés en deux** dès que la caméra bougeait.
   Ce sont des objets de WH2 placés devant les personnages (emplacements 300+, 17 tuiles de haut). Le moteur de
   sprites de WHP écrit leurs positions pendant l'image (lignes 112-234), WH2 pendant le VBL : le haut de l'objet
   gardait l'ancienne position, le bas prenait la nouvelle. Correction (`src/asm/fg.s`, banques de ces deux stages) :
   chaque objet reçoit une colonne « relais » devant lui (1 pixel de large, tuile vide 0x10) ; sa première colonne
   y est chaînée, et le VBL recopie la position que le moteur a calculée dans le relais. L'objet entier change donc de
   position en une fois, entre deux images, comme dans WH2. Seuls les objets créés par le code de stage de WH2 passent
   par le relais (appel de l'allocateur WH2 0x20B4A2) ; les portraits de WHP gardent l'allocateur d'origine.
5. **Écritures VRAM du VBL au milieu de celles de la boucle principale.** En DM, le moteur de sprites de WHP tourne
   parfois jusqu'à la fin de l'image ; le VBL l'interrompait et déplaçait l'adresse VRAM (B2_POS, puis le relais),
   d'où des sprites mal écrits (vu sur les portraits pendant la mise au point du point 4). B2_VBL applique désormais
   le même test que l'interruption ligne à ligne (`vrbusy`, partagé avec elle) : si la boucle principale était dans
   une routine qui écrit en VRAM, rien n'est écrit en VRAM pendant ce VBL (position de départ des couches reprise à
   l'image suivante).

6. **Barre de vie DM sur l'écran de continuation.** WHP n'affiche ses barres qu'en combat (`$3004` = 2, 0x454F2) ;
   la barre DM était réimprimée à chaque image, donc restait au-dessus de l'écran CONTINUE. Elle n'est plus imprimée
   hors combat (son calcul continue). Contrôlé sur des séquences complètes (présentation, combat, K.-O., YOU LOSE,
   continuation, GAME OVER) des stages 0x15, 0x19 et 0x1B. Le décor du stage reste visible derrière CONTINUE, comme
   dans WHP. Une première version qui sautait aussi le calcul de la barre laissait un caractère « v » parasite sur
   l'écran GAME OVER (écrit par l'objet WHP 0x101600) ; cause exacte non établie, absente avec la version retenue.

7. **Ciel de la cage (et variante du stage 0x18) toujours le même.** WH2 tire la variante (WH2 0x10FF6) avec ses
   compteurs d'images `$206/$207`, qui dépendent du temps passé par le joueur dans les menus. WHP remet ce compteur à
   zéro après le dernier choix du joueur : au début du combat il valait toujours 0x4C7, d'où toujours le ciel de jour
   (relevé : seuls 3 octets du BIOS différaient dans toute la RAM entre deux parties décalées). Correction : la sortie
   du sélecteur de mode (`enter.s`) garde le compteur de WH2 du sélecteur en 0x10EB60, ajouté au tirage par B2_LAYI.
   Mesuré : selon le moment du choix, variantes 5, 4 et 1 (jour, nuit, couchant), comme dans WH2.

Bancs ajoutés : défauts D et E dans `bgcheck.lua` (grand objet de premier plan déplacé pendant les lignes visibles :
avant 506 et 1 021 images sur 1 021 pour 0x15 et 0x16, après 0 sur les huit stages) ; `tools/mame/bgsig.lua` et
`tools/analyse/bgsig.py` (colonnes de décor et paires de colonnes voisines vues dans WHP R mais jamais dans WH2).
La comparaison stricte à position égale n'est pas un critère : WH2 lui-même montre plusieurs contenus pour une même
position (accumulateurs fractionnaires de la caméra, 12 à 17 % des cas). Les colonnes absentes de WH2 restantes
(0 à 16 par stage, sur 69 à 118) ont été vérifiées à l'image : variantes animées ou positions non visitées par le
combat WH2 ; la cage diffère entièrement car la variante de ciel tirée n'est pas la même.

8. **Objets des pièges coupés** (27/11) : même cause que le point 4, sur les objets du premier pool (82+) des stages
   WH2 0x15, 0x17 et 0x1A, traversés par le faisceau au moment de l'écriture à presque chaque image (défaut E : 597,
   772 et 912 images sur 1 021). Le relais (`fg.s`) couvre désormais les deux allocateurs (WH2 0x20B3CA → 0xF5C4 et
   WH2 0x20B4A2 → 0xF69C) dans toutes les banques ; son code est rangé dans les cases de palettes 24-47 de la seconde
   moitié (chargées comme palettes 0xD8-0xEF, inutilisées, comme les scripts du coin de la première moitié), ce qui
   rend 248 octets aux banques 2 et 3. Défaut E : 0 sur les huit stages ; pool ≤ 94.

Limite assumée : les personnages restent écrits pendant l'image par le moteur de WHP, comme dans WHP.

Contrôlé sans écart : ciels de la cage (trois palettes de WH2 selon la variante tirée : jour 0xCB, couchant 0xD1, nuit
0xD2 ; le ciel bleu de WHP R est la variante « jour », vue aussi dans WH2), feu des barils (0x15), bandeau lumineux et
texte du sol (0x1B), pas d'autre effet de décor WH2 sur les stages DM (`$3032` = 0). Défaut C : du même ordre que WH2.
Limite assumée : 2 à 9 % de lignes du sol écrites en moins que WH2 (lignes sautées par la protection de
l'interruption ; 0x18 est le plus touché).

Son de la scie (usine, 26/11), relevé sur 1 200 images de combat (commandes 68k→Z80 et écritures YM2610) :
WH2 envoie 0xBE une image sur deux tant que la scie est à l'écran (203 commandes) ; chaque commande relance sur le canal
ADPCM-A 3 le même échantillon de 1 280 octets (≈ 0,14 s, WH2 V 0x2DB200), niveau 0x1C sur 0x1F, deux voies. WHP R :
177 commandes (préfixe 0x04), 178 relances sur le canal 3, niveau 0x1C, échantillon identique octet pour octet
(dm-v4 0x82900), même rythme. Le canal 3 n'est utilisé par la musique dans aucun des deux jeux (musique : FM et ADPCM-A
0, 1, 2, 5). Le bourdonnement continu est donc celui de WH2. **Décision de Nicolas (26/11) : niveau gardé tel quel, fidèle à WH2.**

## Place (27/11)

Archive `whpdm.zip` : 24,2 Mo → 19,8 Mo ; ROM cumulées : 53,4 Mio → 44,4 Mio.

- **R du titre** : `dm-c9`/`dm-c10` passent de 2 Mo à 4 Ko chacune (6 tuiles dans les 512 premiers octets, contenu
  identique).
- **C-ROM de WH2** (12 Mo, 98 304 tuiles) : seules 13 568 tuiles sont gardées, les autres mises à zéro, et les paires
  raccourcies (c1/c2 512 Ko, c3/c4 1 Mo, c5/c6 2 Mo). Liste `tools/build/dm/wh2_tuiles.txt`, produite par
  `tools/analyse/wh2tiles.py --liste` : tuiles des images WH2 exportées par le portage (objets DM, flamme, étincelles,
  squelettes des 14 personnages, pièges des huit stages, images citées par le code de résultat, d'intro, de bonus et
  de l'arbitre), plus les tuiles affichées relevées sous MAME (`TILES=` dans `drive.lua` : 32 scénarios, combats
  complets des huit stages, trois ciels de la cage et du stage 0x18), chacune élargie à son bloc de 256 tuiles.
  Vérifié : 448 captures (titre → sélecteur → combat → GAME OVER, huit stages) identiques pixel à pixel avant et après ;
  32 scénarios OK ; `wh2tiles.py --check` : aucune tuile affichée hors de la liste. Risque résiduel : une image de WH2
  affichée par un chemin non relevé et hors des blocs gardés apparaîtrait vide ; relancer `--check` sur de nouveaux
  relevés après tout ajout.
- **Non fait, avec la raison** :
  - Regrouper les banques P2 DM (6 × 1 Mo, chacune une copie de la banque haute de WHP pour ~34 Ko propres) : la seule
    zone de WHP dont l'inutilité en DM est démontrée (données des stages WHP, 0x2F7800-0x2FFFFF) est déjà réemployée ;
    aucune autre zone libre ≥ 2 Ko dans WHP, et « non lue pendant un essai » ne suffit pas à prouver qu'une zone ne
    sert jamais.
  - `dm-v4` : occupée jusqu'à 0x126800, une taille de 1 Mo ne suffit pas ; gain possible de 0,5 Mo seulement avec une
    taille non standard (1,5 Mo).
  - Code commun des banques : 12 octets libres dans la zone de code (0x2F8800-0x2F9FFF) après les corrections du
    26/11 ; le test de plage VRAM est désormais partagé entre l'interruption ligne à ligne et le VBL.
- **Code commun (27/11, soir)** : seconde zone de code commune `.b2x` (0x2F8400-0x2F85FF), à la suite de `fg.s` dans les
  cases de palettes 24-47 de la seconde moitié de DMPAL (chargées comme palettes 0xD8-0xEF, inutilisées en DM ; les
  scripts du coin tiennent tous dans la première moitié, 686 octets sur 768). Le son WH2 (`scr_snd`, `snd_wh2` et sa
  table de 256 octets, 434 octets) y est déplacé tel quel : octets identiques à l'ancienne construction, seuls changent
  les trois sauts qui y mènent. Zone de code : 12 → **446 octets libres** ; `.b2x` : 78 octets libres. 32 scénarios OK. (372 octets libres après le
  portage du recadrage contre le mur, le même jour.)
  Ne rien y mettre qui écrive en VRAM sans ajouter sa plage à `rtab`.
  Si la place manque encore : les cases 55-60 (192 octets par moitié) sont libres mais chargées comme palettes
  0xF7-0xFC, dont l'usage en DM n'est pas prouvé nul ; au-delà, étendre la commutation de banques (voir SUITE.md).

## Reste à faire

1. **Valider la révision complète sous MAME** avec le BIOS et les données locales du constructeur. Relancer les scénarios NORMAL, Deathmatch, huit arènes et cinq arènes à pièges. Comparer en match avec WH2 le moment des impacts, le rendu et la trajectoire jusqu'au retour au contrôle, les interactions de la glisse avec les prises et les collisions, le compte et le relevé, les trois chutes et le temps écoulé. Vérifier aussi le déroulement visuel du choix de mode et de l'écran VS.
2. ~~IA Deathmatch~~ : riposte et bouton D hors périmètre (décision du 25/11) ; comportement près des murs et des pièges observé le 27/11 (voir « IA près des murs et des pièges : relevé »).
3. ~~Compléter l'audio Deathmatch~~ : musique faite ; effets SSG du MODE SELECT portés le 27/11 (ci-dessous, décision
   de Nicolas : « comme WH2 »).

**Effets SSG du MODE SELECT (27/11)**. Relevé sous MAME : seuls 0xEE (curseur, image 1901) et 0xEC (validation, 1953)
sont des effets SSG de WH2 envoyés par WHP R ; aucun en combat. Les entrées WH2 0xEB-0xEE (`00 30 0n 11`) jouent la
séquence SSG n sur les canaux A et B ; l'extension les passe au pilote de WHP, qui lit **ses** séquences n (table
`(0x2E08)` : WH2 0x5FA7, WHP 0x6121). Les séquences ont la même construction, sans adresse absolue ; seuls changent le
paramètre de la commande 0x3F (WH2 0x0F, WHP 0x03) et les volumes (commande 0x56) : canal A de 0xEC, WH2
0x0E/0C/0B/09/07/05/03 contre WHP 0x0C/0A/09/07/05/03/01 ; canal B 0x0C/08/… contre 0x0A/08/…, dernier pas 0x01 contre 0x00.
Pour jouer les octets de WH2 (117 octets pour n = 2 et 4), il faudrait une zone lisible par le Z80 pendant toute la
lecture : la zone fixe 0x0000-0x7FFF n'a aucun trou de 48 octets ; la fin vide du M1 (0xF223-0xFFFF) n'est visible
en 0xF000 que si le port 0x08 vaut 0x1E, ce que les musiques de type 1 de WHP changent ; les séquences 1-5 de WHP
peuvent aussi être appelées par ses musiques (commande de séquence 0x1E1D, index 0-31), donc pas de remplacement sur
place. Solution retenue : une copie en RAM à la demande.
- **Porté (27/11, décision de Nicolas : « comme WH2 »)**. `build_snd.py` range les séquences SSG de WH2 des commandes
  0xEB-0xEE (canaux A et B) en banque 8 (0x9600, `SSG_TAB`). Après le départ de l'effet par le pilote de WHP,
  `ext.asm` appelle `ssgfix` (rp.asm, banque 8), qui recopie les séquences de WH2 dans `SSGBUF` (0xFD60, 64 octets
  au plus, dans l'ombre FM du rejeu) et y pointe les canaux A et B. Ce n'est pas fait pendant le rejeu d'une
  musique de WH2 ; au départ d'une musique de WH2, `ssgkill` termine un tel effet encore en cours.
- **Second écart trouvé en route** : le masque de bruit initial du canal SSG B vaut 0x0A dans WHP (table M1 0x01F5)
  et 0x10 dans WH2 (0x01EF). Avec 0x0A, le pilote coupe le son du canal B : même avant ce portage, WHP R ne jouait
  que le canal A de ces effets. `ssgfix` pose 0x10 ; la commande de WHP suivante remet 0x0A (seulement si la
  valeur est encore 0x10, sinon la valeur du pilote de WHP est laissée).
- **Vérifié** (`tools/mame/ssglog.lua`) : écritures YM2610 des registres SSG 0x00-0x0D identiques à WH2, dans le
  même ordre, pour 0xEE (80 écritures) et 0xEC (134 écritures). Écart de temps de 12 ms au plus, moins d'un tic du
  pilote : c'est la phase du tic au moment de la commande. Musique DM, mode normal et 32 scénarios OK.
4. ~~Vérifier les cas spéciaux d'impact~~ : **fait le 27/11**, WH2 0x2C794 ne peut pas se déclencher dans WHP R (voir « Impact spécial » plus bas) ; la neutralisation est fidèle.
5. **Valider sur cartouche**. Tester les banques P2 jusqu'à la banque 7, l'adressage des sprites et les extensions M1/V, puis contrôler le défilement ligne à ligne et l'audio sur le matériel cible.

## Décor mélangé / écran noir au K.-O. (interruption ligne à ligne)

Cause : l'interruption timer du sol portée de WH2 (code RAM 0x10EA80) écrit l'adresse VRAM 0x8432 puis le X de la ligne.
Le registre d'adresse VRAM n'est pas relisible : si la boucle principale était au milieu d'une suite d'écritures VRAM,
la suite partait dans SCB4 (X des sprites 51+). WH2 fait toutes ses écritures VRAM pendant le VBL ; WHP les fait pendant
l'image (moteur de sprites 0xBB5E, jusqu'aux lignes du sol), d'où des colonnes du décor décalées et des bandes noires
durables, surtout au K.-O. (images chargées).

Correction (`rinst`/`rirq`, b2code) : l'interruption lit le PC interrompu ; s'il est dans une routine qui écrit en VRAM
(0x9900-0xEAC5 hors boucle d'attente du VBL 0xEAC6-0xEACF, 0xEAD0-0xFAFF, 0x139B0, 0x45C1C, 0x4D7C0, banque haute
0x208B00-0x20A5FF, 0x230000, panorama 0x2F8900-0x2F8DDF), la ligne n'est pas écrite mais l'entrée est consommée.
Mesure (stage 0x1A, 1300 images de combat) : 1,5 % des lignes sautées, la plupart pendant le VBL (invisibles).

Limite restante : voir « Clignotement du décor » ci-dessous (mesure du 28/11).

### Clignotement du décor en haut de l'image et sûreté de l'interruption (27-28/11)

Signalé par Nicolas : « de temps en temps … ça clignote entre le fond et ce qui est derrière les personnes ».
Relevé (`tools/mame/rsck.lua`, 900 images de combat par stage, adversaire ordinateur au coin) :

- **Haut de l'image décalé d'une image** (70 à 142 pixels). Image chargée : le VBL tombe pendant une écriture VRAM de
  la boucle principale, B2_VBL saute B2_POS (X/Y de départ du sprite 50). Le haut de l'image prend alors le X de la
  dernière interruption de ligne, une valeur du bas du sol. Exemple : stage 0x18, image 3415, camion et tente décalés
  de 95 pixels.
- **VRAM corrompue** par l'interruption de ligne pendant le VBL : elle écrivait dans le sprite 50 alors que le VBL de
  WHP avait interrompu la boucle principale au milieu de l'effacement SCB3 (0xBC04). La suite de l'effacement partait
  dans SCB4, sur les X des sprites 51 et suivants. Six cas en 4 500 images sur l'ancienne version (stades 0x15, 0x16,
  0x1A, 0x1B).

Corrections (b2code.s) :

1. `rirq` : une interruption tombée dans le VBL de WHP (masque du SR interrompu non nul) n'écrit rien. Le test des lignes
   du sol visibles reste le même : leur masque était toujours nul dans le relevé.
2. `rirq`, lignes du VBL (compteur ≥ 0x1F0) quand la boucle principale est libre : X et Y de départ de la couche,
   comme B2_POS, à la place d'une valeur de la table.
3. `B2_VBL` : si la boucle principale est au milieu d'écritures VRAM, `rsaddr` cherche son adresse VRAM courante à
   partir de ses registres. Le VBL de WHP les a sauvés : d0, d2 et d3 se trouvent en 8, 16 et 20. Si l'adresse est
   connue, B2_VBL écrit B2_POS et FGVBL puis remet l'adresse. Si le genre est « sûr », B2_VBL écrit sans rien remettre.
   Sinon, comme avant, il n'écrit rien.
   - Les formules couvrent les routines les plus souvent interrompues : effacement SCB3 0xBBF8, colonnes SCB1 0xC39A et
     0xC3F0, boucles d'appel 0xC06E/0xC08E, recherche d'objet 0xBBA2 et retour de 0xF9E0.
   - Elles sont décrites dans `tools/build/dm/rsmap.py` (un quartet par instruction). La construction vérifie la carte
     assemblée.
   - `rsck.lua` contrôle chaque reprise de la boucle principale après une écriture faite en interruption.

Mesures (nouvelle / ancienne version, 8 stades) :

| Mesure | Nouvelle version | Ancienne version |
| --- | --- | --- |
| VRAM corrompue | 0 | 6 |
| Adresses remises par B2_VBL | 7, toutes justes | — |
| Écart du haut de l'image, 7 stades | ≤ 6 px | 89 à 142 px |
| Écart du haut de l'image, stage 0x16 | 48 px, un cas (routine sans formule) | 89 px |
| Images perdues, stage 0x18 | 7 / 900 | 7 / 900 |

Les 32 scénarios passent.

**Limite restante, mesurée** : les lignes du sol pendant lesquelles la boucle principale écrit en VRAM sont toujours
sautées. Elles gardent le X de la dernière ligne écrite, pour une image. Selon le stage, cela touche de 0 à 3 % des
lignes du sol et de 0 à 50 images sur 900 avec plus de 8 pixels d'écart, au plus 132 pixels en bas du sol. Ce sont
les images chargées (K.-O., pièges).

Le même calcul d'adresse a été essayé à chaque ligne (interruption en ROM). Il coûtait près de 700 cycles, pour
768 cycles par ligne. Sur une série de lignes occupées, le VBL ne passait plus et la boucle principale restait bloquée
(image figée, table du sol lue au-delà de sa fin). Une écriture une ligne sur deux réduisait ce coût sans écarter le
blocage. Abandonné.

Pistes : formules dans la copie RAM seulement pour la boucle d'effacement (sûre et courte), ou moteur de sprites
de WHP déplacé hors des lignes du sol. Aucune n'est faite.

Éclair du K.-O. : WHP passe en banque de palettes 1 pendant 0x20 images (0x4D9EA, $30B0). En DM cette banque n'est pas
préparée → écran entièrement noir ; WH2 n'a pas d'éclair au K.-O. DM → supprimé en DM (relais 0x4D9CC, B2_NOFL).
Mode normal inchangé (éclair blanc vérifié).

## Cage (WH2 0x1C) : caméra fixe, sol et piliers complets

Symptôme : sur la cage, sol grillagé noir sur la gauche et pilier gauche absent, quel que soit le ciel tiré.
Mesure sous MAME du compteur de colonnes du panorama ($21A, ±160) : WH2 fait défiler ses arènes DM
(0x12 -158/+116, 0x13 -161/0, 0x15 -138/+6, 0x16 -65/+160, 0x17 -157/+80, 0x19 -161/+14, 0x1A -147/+35) sauf la cage,
où la caméra reste à 0. WHP R la faisait défiler jusqu'à ±160 : le panorama redessinait des colonnes que WH2
n'affiche jamais (colonnes A 9-23 vides).

Correction : sites TRAP 0xF334/0xEF9C (pas de caméra de WHP 0x16A86/0x16AF6) → B2_H2L/B2_H1L. Sur le stage 0x1C le pas
est refusé ($3010 rétabli, d0=0 : la boucle de WHP s'arrête sans bouger la caméra) ; sinon panorama WH2 inchangé.
Ne pas brider les autres stages : les pièges de 0x17 et 0x19 (code WH2 0x2FD314…) ne se déclenchent que si le compteur
du panorama est à -159 ou moins (caméra contre le mur), comme dans WH2.

Tests pièges : nouveau scénario `tools/mame/stgtrap.lua` (aller-retours vers chaque mur en frappant), au lieu du simple
aller-retour de `stg.lua` dont le contact avec un piège dépendait du hasard du combat (trap_1a ratait, trap_17/19 aussi
selon la construction). Résultat : 5 modes, 8 stages, 5 pièges OK.


## Reprise sur les dumps utilisateur (24/11/2026)

- Les trois archives originales ont été ouvertes et leurs CRC ZIP contrôlés. Normalisation locale réussie : WHP C1/C2, inversion des deux moitiés de 2 Mio ; C3–C6, réduction des doublons strictement identiques. Les 25 composants des deux jeux et les 5 composants BIOS uniques sont acceptés par `tools/build/prepare_inputs.py`. UniBIOS 4.0 authentifié par CRC et SHA1 de référence.
- Audio : inventaire réel par `tools/analyse/sound_commands.py` : 80 entrées préfixables de type 0x40 (table alternative WH2, commandes 0x04–0x53 incluses), aucune dans la plage préfixable de la table principale. Attention : entrées, pas nombre de morceaux distincts. Le portage du séquenceur reste nécessaire. Les 8 préconditions binaires des patches M1 de `build_snd.py` correspondent au M1 WHP fourni. Analyse indépendante des 256 descripteurs ADPCM-A : 112 réemplois directs, 136 plages distinctes ajoutées, occupation V4 0xCA500 octets, marge 0x135B00. Aucun test d'écoute ni mesure SSG.
- Impact spécial : inspection statique du P1 WH2 au PC 0x2C794 : la routine lit le mot 8(a0), compare les seuils d'image 0x46D4, 0x4710, 0x475C et 0x4764, puis, sur le chemin retenu, échange a0/a5 et appelle 0x29548 puis 0x2C7C8. Cela confirme une condition dépendante de l'image, et non une réaction générique applicable à tous les personnages. Identifier les images équivalentes et le rôle des deux appels dans WHP avant d'activer le relais. Aucun portage de ce cas revendiqué.
- **Impact spécial, conclusion (27/11)** : les images testées sont celles de la réaction « gelé » de WH2, états 0x6C (sol)
  et 0x7C (air), commune aux 15 personnages (image propre 0x46D4 + 4 × perso, images communes 0x475C/0x4760/0x4764 ;
  son 0xA8, même construction que la flamme 0x6A). WH2 y entre par les coups de type 0x330/0x331 (tables 0x3088E/0x308D2).
  Quand un piège (pointes 0x2BF08, scie 0x2C294) touche un joueur gelé, WH2 lance l'objet 0x29548 (images 0x4710+,
  projeté vers le haut : la glace qui éclate) puis 0x2C7C8 remet l'octet $20 du joueur. Dans WHP, aucun script des
  19 personnages n'emploie 0x46D4-0x470F ni 0x475C-0x4764 (balayage des 19 × 0x180 états ; seul le perso 12 utilise
  0x4740-0x4748, hors des plages testées) : la condition est toujours fausse dans WHP R, et le `rts` actuel donne
  exactement le comportement de WH2.
- Limites : MAME, binutils m68k, z80asm et Capstone indisponibles dans le banc local ; le téléchargement réseau des outils n'a pas pu être réalisé. Captures MODE SELECT et ressources graphiques générées toujours absentes. Aucun build complet, aucune validation de combat ni test physique réalisé dans cette session. Les quatre points de la feuille de route restent ouverts.

## Lignes du sol sautées : place et B2_RSLOW (28/11, branche `essai-sol`, NON MESURÉ)

Écrit sans les ROM dans la session : rien de ce qui suit n'a tourné sous MAME. Fusionné dans `main` le 29/11 à la demande de l'utilisateur, sans validation MAME de cette révision. À valider par `test_modes.py --all`, `rsck.lua` et
`bgsig.lua`/`bgsig.py`. Voir [le relevé de qualification](VALIDATION_2026-11-29.md).

**Place.** Accès RAM absolus (0x100000-0x10FFFF) du code commun passés en `d16(a6)` : 115 opérandes, 2 octets chacun.
Hypothèse déjà présente dans le code : l'interruption du sol de WH2 fait `lea 0x108000,a6` puis `rte` à chaque ligne,
sans sauvegarde ; le combat DM repose donc déjà sur a6 = 0x108000 dans toute la boucle principale. Par prudence, rien
n'est changé dans B2_VBL, B2_POSR, la copie RAM de l'interruption, vrbusy et rsaddr. Les trois `jsr B2_POS` passent en
relatif au PC. Vérifié hors MAME : chaque ligne modifiée, assemblée seule avant et après, désassemble vers la même
adresse effective (114 lignes, 0 écart) ; symboles `B2_` et entrées fixes 0x2F88E0-0x2F88F4 inchangés ; aucun banc ne
vise une adresse interne du code commun. Gain (assemblage avec données vides) : `.b2` 4486 → 4274 octets (212),
`.b2x` 238 → 214 (24). Libre : environ 274 octets dans `.b2`, 42 dans `.b2x`.

**B2_RSLOW.** Quand l'interruption du sol tombe dans le moteur de sprites de WHP (0xBBA2-0xBC0F, plage la plus
fréquente des lignes sautées), la ligne est écrite au lieu d'être sautée, d'après `rsmap.py` (vérifié par `rsck.lua`) :
0xBBA2-0xBBFB, genre 1, rien à remettre ; 0xBBFC-0xBC0F, genres 6/7, adresse 0x8200 + d3/2 (+1) remise. Ailleurs,
comportement précédent. Copie RAM : saut ajouté derrière vrbusy, gardé par un test de la banque DM (mot 0xEC60 en
0x2F8802), 190 octets sur 192. Coût estimé (tables 68000) : 568 cycles par ligne écrite contre 320 pour une ligne
sautée, et ~700 pour l'essai abandonné du 27/11 ; le chemin du VBL est inchangé. Risque à mesurer : sur ces lignes, la
boucle principale de WHP n'a plus que ~200 cycles par ligne au lieu de ~450 (ralentissement possible des images
chargées). Effet attendu d'après la mesure du 28/11 : 25 à 50 % des lignes sautées récupérées.

## Validation de B2_RSLOW (29/11)

Build complet réussi sous MAME 0.276 : 38/38 scénarios. B2_RSLOW est exercé dans les huit arènes (10 191 écritures sur 353 506 écritures raster relevées). rsck.lua : zéro corruption sur 10 363 reprises; des écarts temporaires de perspective subsistent, notamment au stage 0x18. Les mesures détaillées et les limites figurent dans [BUILD_2026-11-29.md](BUILD_2026-11-29.md). Les sections antérieures restent historiques.
