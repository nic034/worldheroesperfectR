# Journal des révisions

Ce journal suit la branche `main`. Les commits sont présentés du plus récent au
plus ancien. **La dernière modification de la ROM et du kit IPS est
`31654ca`** ; les commits suivants ajoutent des bancs, des résultats et
de la documentation, sans changer les octets du kit publié. Pour les versions
antérieures à l'historique Git ci-dessous, voir la
[restauration des versions](docs/RELEASE_RESTORATION.md).

## 20 décembre 2026

**Suivi matériel :** le contact doit tester sur NeoSD standard / AES. Les deux exports C32 de 18:52:57 et 19:16:07 CET sont identiques octet pour octet (84 283 392 octets, même SHA-256). La ROM reste celle de `31654ca` ; aucun nouveau delta IPS. Résultat matériel en attente. [Fiche de suivi et critères d'acceptation](docs/NEOSD_HARDWARE_FOLLOWUP_2026-12-20.md).

Validation complémentaire : [matrice des transitions Death Match et exports](docs/DEATHMATCH_TRANSITION_MATRIX_2026-12-20.md). 256/256 transitions AES (standard et C32 simulée, deux vitesses) et 54 transitions MVS ciblées aboutissent au combat suivant sans reboot ni exception. Deux écarts de sol MVS historiques (12 et 28 px) restent ouverts. Tous les formats exportés passent le contrôle des données ; aucun nouveau delta ROM.

Dernière validation : [reproduction ciblée Janne/Fuuma et Zeus/Janne](docs/RASTER_TRANSITION_JANNE_FUUMA_2026-12-20.md) du redémarrage après Exploding Spike. Le kit `31654ca` passe là où les deux versions optimisées antérieures échouent ; aucun nouveau delta ROM.

| Commit | Nature | Révision et vérification |
| --- | --- | --- |
| [`b0f6018`](https://github.com/nic034/worldheroesperfectR/commit/b0f6018f2160f3210067af53183320d2403e869b) | Validation | 256/256 transitions AES (MAME standard et C32 simulée, Standard/Turbo) ; 54/54 transitions MVS ciblées sans reboot ni exception. Deux écarts de sol MVS historiques (12 et 28 px) encore ouverts ; tous les exports passent les contrôles de données. [Matrice et limites](docs/DEATHMATCH_TRANSITION_MATRIX_2026-12-20.md). |
| [`532c708`](https://github.com/nic034/worldheroesperfectR/commit/532c708eb2ce45a7203d263e957ba80f45f8dd4d) | Validation | Reproduction du reboot après Exploding Spike et confirmation en MAME du correctif avec Janne et Fuuma, dont rejeu ciblé Zeus/Janne. [Rapport](docs/RASTER_TRANSITION_JANNE_FUUMA_2026-12-20.md). |
| [`17a5f3b`](https://github.com/nic034/worldheroesperfectR/commit/17a5f3ba2d5dcef23abffb71a1bf2bc93e70b98f) | Validation | Matrice des 19 × 19 paires ordonnées, deux modes, AES et MVS : **1 444/1 444 entrées en combat qualifiées** avec 180 images stables. Sur les essais initiaux, 1 441 réussissent et trois échouent dans MAME avant la sélection (`IN5`). Chaque route concernée réussit deux réessais identiques ; les sept réessais, dont un nouvel `IN5`, restent dans les [preuves](docs/PAIRWISE_COMBAT_MATRIX_2026-12-20.md). Aucun combat complet n'est déduit de cette matrice. |
| [`5cd2d64`](https://github.com/nic034/worldheroesperfectR/commit/5cd2d64f661b62ab9343763e58f92873147b9f81) | Validation | **38/38 campagnes solo J2 accélérées** passent sur AES, en Normal et Death Match : fin du personnage J2, crédits, Game Over et retour au titre. La route solo J2 sur MVS n'est pas encore établie. [Rapport](docs/ENDING_CAMPAIGN_MATRIX_2026-12-20.md). |
| [`6f1a122`](https://github.com/nic034/worldheroesperfectR/commit/6f1a122) | Validation | Ajout des **228 routes gagnantes complémentaires** par Time Over et piège scie sur la ROM finale, portant la matrice des résultats accélérés à **912/912 routes qualifiées**. Un démarrage MAME `IN5` et deux réessais réussis sont conservés. [Rapport](docs/COMBAT_OUTCOME_MATRIX_2026-12-20.md). |
| [`31654ca`](https://github.com/nic034/worldheroesperfectR/commit/31654ca) | **ROM et kit IPS** | Rétablissement du retour en banque 0 avant les fins Death Match, correction de l'état de caméra de Jack, retour de Zeus vers les crédits communs et restauration du classificateur raster interbanques des arènes `0x17` et `0x18`. Le kit, le patcheur et le XML sont publiés dans [`patches/`](patches/). **76/76 campagnes solo J1 accélérées** passent sur AES/MVS, en Normal et Death Match, avec fin, crédits, Game Over et retour au titre. [Validation et empreintes](docs/PATCHER_VALIDATION.md#combined-ending-and-bank-handoff-release-20-december-2026). |
| [`4702b48`](https://github.com/nic034/worldheroesperfectR/commit/4702b48) | **ROM et kit IPS** | Correction des glyphes japonais superposés à la barre de vie de l'arène pétrolière Death Match (`0x15`) et de la palette de la réplique japonaise de Zeus. Vérification visuelle AES/MVS dans MAME et contrôle C32 ; essai NeoSD physique à confirmer. [Rapport](docs/DEATHMATCH_VISUAL_FIX_2026-12-20.md). |
| [`c161cdc`](https://github.com/nic034/worldheroesperfectR/commit/c161cdc) | Banc de test | Qualification du Continue à deux joueurs et stabilisation du scénario de piège dans le banc MAME. [Banc matériel](docs/HARDWARE_BENCH.md). |

## 19 décembre 2026

| Commit | Nature | Révision |
| --- | --- | --- |
| [`a92e7d9`](https://github.com/nic034/worldheroesperfectR/commit/a92e7d9) | Banc de test | Le scénario Continue attend la confirmation du mode par les deux joueurs avant de poursuivre ses assertions. |
| [`e5f67b2`](https://github.com/nic034/worldheroesperfectR/commit/e5f67b2) | Point de départ Git disponible | Instantané du projet avec le stockage compact des commandes d'animation et le décodeur de signaux sonores ajusté. Ce commit rassemble aussi les travaux antérieurs ; il ne constitue pas un historique détaillé de chacun d'eux. [Notes d'architecture](docs/ROSTER_INTEGRATION.md). |

## Identification du kit actuel

| Fichier | SHA-256 |
| --- | --- |
| [`patches/WHPR_IPS.zip`](patches/WHPR_IPS.zip) | `1f7f5ef348b357ba79c8cdeb55c9d23ca83ec4d081f12bf25f7b1cccbdba6439` |
| `WHPR.neo` standard généré | `de9036a08e08afab7b99675f50b4e779eb4414639a58315f0830e7d9e2832b3a` |
| `WHPR_NeoSD_C32.neo` généré | `46f9fbfbefee80ae6ca11b635b5a8a8b6d82d32d16f7f10a80f28764d260458e` |

Ces empreintes sont celles du [kit compact actuel](docs/PATCHER_VALIDATION.md#current-compact-kit).
Le [fichier de contrôle](patches/SHA256SUMS) couvre le ZIP IPS, le patcheur
autonome et le XML distribués dans `patches/`.

## Qualification encore ouverte

- Les matrices de résultats et de fins utilisent des combats accélérés ; les
  combats complets à vie normale, toutes les attaques contre toutes les
  défenses et les fins correspondantes restent à étendre.
- La campagne solo J2 n'est qualifiée que sur AES. Les autres configurations
  de crédits MVS et la validation sur NeoSD, MiSTer et consoles physiques
  restent à faire.
- Le banc matériel détecte encore les écritures octet héritées à l'adresse
  miroir `0x2FFFFE` du registre de banque. Les trois démarrages MAME `IN5`
  initiaux de la matrice des paires et leurs réessais restent consignés.

Le [suivi détaillé](docs/SUITE.md) contient les autres scénarios et corrections
à compléter.
