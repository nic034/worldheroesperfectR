# Qualification WHP R — 29/11/2026

> Historique des blocages résolus : voir [le rapport de build final](BUILD_2026-11-29.md) pour la compilation réussie et les 38/38 tests du mod.

Révision des sources examinée : `9b5efce89e5241c4190c79c534ea4fbe278c8a3c` (fusion de validation-finale et essai-sol).
Les résultats ci-dessous sont ceux des archives utilisateur préparées et des jeux originaux, **pas** un verdict sur le ZIP WHP R fusionné.

## Résultats locaux observés (MAME 0.276)

- 11 composants WH2, 14 WHP et 5 composants BIOS normalisés et contrôlés par CRC. Démarrages AES des deux jeux originaux, 14 secondes émulées rapportées dans les journaux.
- UniBIOS 4.0 : remplacement du fichier erroné du ZIP BIOS par la copie authentifiée fournie séparément (CRC32 A7AAB458).
- MODE SELECT WH2 : `SNAP frame 1141 palbank 1`; RAM 65536, palettes 8192 et VRAM 69632 octets.
- Logo WHP capturé au titre et dans la démo; génération des six C-ROM WH2 (entrées de 2 Mio chacune) et de dm-c9/dm-c10 (4096 octets chacune).
- Quatre pistes YM2610 relevées sur 300 secondes chacune : 1d = 328986, 28 = 258466, 50 = 316826, 16 = 319558 écritures; total 1223836.
- Référence WHP NORMAL : `WHPR_RESULT normal_reference PASS`. Début f1579 (minuterie 99, vies c0/c0), impact f1700 (c0/b5), temps écoulé f4648 (c0/9b), résultat f4796 (perdant 2).
- L'audit auxiliaire `-verifysoftlist` a échoué sur une syntaxe de commande (trop d'arguments); il n'est pas comptabilisé comme un contrôle MAME réussi. Les journaux de démarrage ne signalent pas d'erreur ROM, mais signalent l'absence de périphérique ALSA seq.

## Empreintes SHA-256 des entrées générées

| Fichier | SHA-256 |
|---|---|
| dm-c9.c9 | 668f350db27cb834deb87384914df40682366e28bc1b9cedbb86f726d164b1f7 |
| dm-c10.c10 | 0747625aa83f7f4568f21377a66e326beeb2b284b75828d92daba47489840579 |
| wh2-c1.c1 | 0e95946c3a8163481d48e1b177de53795be10eb2a8ffe85a5b32c641ba3f8bbe |
| wh2-c2.c2 | 58f4b0bec1c6891eb054b0a691456b5c834a78fe4178915cb02f4b7396fef969 |
| wh2-c3.c3 | 7ff504bc0485a8e6c656df0db6a7fd4a48e3e823260b0e92a2308404b81b3f2e |
| wh2-c4.c4 | 453c46c9e29c43f82c1458eaa5212df0497318f34e9a7b5c1d4d2639948505be |
| wh2-c5.c5 | ea54cc0adc0118f8b837270b0c79698b032974494426d40833015451cc23ce3d |
| wh2-c6.c6 | 313b24b3f9be69a3d55c83f19d2b8842b63abc5dabd62ea4d062a38c295d1f6e |
| wh2_trk_1d.txt | 903dfeb663b8b6f3c869fab882b9eb8b3bc5cb805c1ce57596d577b0b0dbecbc |
| wh2_trk_28.txt | 2e2ed15790dba5a413321c27b802e1aa36d87456ced2ec1d7a30b159f7eb4799 |
| wh2_trk_50.txt | df45e0d22f736966f379a6e752d26b038f8071f4107b3eedf10a3a7b3e2818e9 |
| wh2_trk_16.txt | bde7b4a1fe6815fe9f7c32650c339066885fc949d3b18728394e61bce0128628 |

Archives locales : WHPR_entrees_preparees.zip et WHPR_validation_journaux.zip. Elles ne sont pas intégrées au Git.

## Corrections et qualification restante

Les contrôles statiques de la fusion essai-sol ont vérifié 115 conversions d'opérandes (114 lignes) et 22330 cas du modèle arithmétique SCB3, sans écart. Ce n'est pas une exécution 68000.

Le banc graphique historique ne reconnaissait pas l'écriture du sol depuis B2_RSLOW en ROM et ne couvrait pas toute la copie RAM de l'IRQ. L'outil est corrigé pour obtenir le PC exact du symbole B2_RSLOW_WRITE à la compilation, lié au SHA-256 du ZIP dans whpdm-raster.json. Le nouveau banc conserve ses captures de décor en sortie. Ces modifications d'instrumentation restent à exercer sur un build réel.

**Compilation complète : BLOQUÉE.** Binutils m68k, z80asm et Capstone absents; accès réseau insuffisant pour les installer ou cloner le dépôt dans le banc local. Aucun nouveau whpdm.zip final ni nouvelle softlist avec CRC/SHA1 produits. Les 38 scénarios WHP R n'ont pas été exécutés (0/38), ni rsck et les comparaisons de perspective sur la révision fusionnée, ni le test cartouche.

Après installation de la chaîne de compilation, lancer `bash tools/build/qualify.sh work qualification-20261129`. Le dossier de sortie doit être neuf. Les journaux, l'empreinte du ZIP et la softlist qualifiée restent locaux; le fichier STATUS ne donne PASS qu'après le build et les 38 scénarios automatisés. PASS ne vaut pas validation visuelle ou physique.

## Contrôles des nouveaux outils (29/11, sans ROM WHP R)

- Les 12 empreintes SHA-256 des fichiers C et des relevés musicaux ont été recalculées localement : toutes correspondent. Les deux ZIP de travail passent le contrôle CRC interne (23 et 12 entrées).
- Le lanceur qualify.sh a été vérifié avec bash -n; le blob local contrôlé est identique au blob Git `7abc4bc48acb549e8147cc2dfb373335a6999fc3`. Banc de orchestration avec commandes factices : échec à chacune des quatre étapes (précontrôle, build, MAME, manifeste) -> code 1 et STATUS FAILED; chemin nominal -> code 0 et PASS; réutilisation d'un répertoire existant rejetée. Ces essais ne sont pas une compilation ni des exécutions MAME du mod.
- Le lecteur de carte raster a été exercé isolément avec des données factices : carte correcte acceptée; ZIP absent, carte absente, JSON invalide, cinq adresses invalides et empreinte périmée rejetés (9 rejets, 1 succès).
- Le banc de décor rejette désormais une trace raster vide et affiche séparément le nombre d'écritures via B2_RSLOW. Il n'exige pas que chaque arène déclenche le chemin lent; cette couverture doit être examinée dans les journaux.

## Reprise après fourniture des dépendances (29/11)

Révision de référence : `fafeb078da59ae0f82ceed23aebd14470c7ff023`.

- Binutils m68k 2.44 : extraction du paquet Debian fourni et mise en place de LD_LIBRARY_PATH; as, ld, objcopy et nm fonctionnels.
- Capstone 5.0.7 : construit depuis l'archive source fournie, import Python et désassemblage M68000 testés.
- MAME 0.276 : exécutable fonctionnel, version confirmée.
- Assemblage et édition de liens **réels mais isolés** de l'extrait rinst/rirq/vrbusy/B2_RSLOW de b2code.s : copie RAM 190 octets sur 192, B2_RSLOW 96 octets. Le symbole externe rtab est fixé à une valeur de test et la section est liée à une adresse de test. Aucun de ces octets n'est injecté dans une ROM.
- Deux blocages subsistent : z80asm absent (paquet Debian trixie amd64 z80asm_1.8-2_amd64.deb), et checkout complet absent du conteneur (échec de résolution DNS lors de git ls-remote). Le connecteur GitHub permet de consulter l'arbre et les fichiers texte, mais ne fournit pas l'archive du dépôt au système de compilation. Les archives originales et les captures préparées sont toujours présentes localement.

**Statut actuel :** prérequis 68000 et Capstone résolus; aucun whpdm.zip final construit, 0/38 scénarios MAME du mod exécutés. Ne pas publier de binaire de test ni modifier les CRC/SHA1 de distribution avant une construction effective.
