# WHPR — fiche de test sur matériel

**Plan proposé, résultats initiaux : NOT RUN.** Cette fiche organise des essais
sur AES, MVS, cartouches et MiSTer. Elle ne constitue pas une certification.
Un résultat concerne uniquement la combinaison et les parcours effectivement
observés. Le [banc MAME](HARDWARE_BENCH.md) produit une preuve distincte.

## 1. Identifier la combinaison

Créer une fiche par combinaison. Relever les informations accessibles sur les
étiquettes ou dans les menus ; écrire « inconnu » lorsqu'elles manquent.

```text
Session / date / fuseau :
Statut : NOT RUN
Commit WHPR ou version du kit :
SHA-256 du kit, si connu :
Format et noms des fichiers réellement chargés :
SHA-256 de chaque fichier chargé :
Machine / référence / révision de carte :
BIOS / version / réglages modifiés :
Cartouche ou chargeur / modèle exact / firmware :
MiSTer, si utilisé : carte FPGA / cœur et version ou commit / chargeur :
Support de stockage / système de fichiers, si connu :
Mode vidéo observé PAL ou NTSC / sortie / écran / convertisseur :
Alimentation : modèle et référence de l'étiquette / accessoires utilisés :
Modifications matérielles connues / fréquence modifiée :
Manettes / nombre de joueurs :
```

Pour un export en plusieurs fichiers, conserver leurs empreintes individuelles.
Le hash du ZIP d'installation seul ne prouve pas l'identité des fichiers
effectivement chargés après extraction et copie.
Calculer les hashes sur les fichiers copiés sur le support lorsque c'est possible :

```sh
# Linux : remplacer le nom par celui du fichier testé.
sha256sum WHPR.neo
```

```powershell
# Windows PowerShell
Get-FileHash .\WHPR.neo -Algorithm SHA256
```

Pour NeoSD/NeoSD Pro, préciser le modèle et la machine hôte. Pour BackBit,
préciser le modèle, l'adaptateur éventuel et l'export utilisé. Pour MiSTer,
identifier le cœur chargé : sa réussite ne démontre pas le comportement
électrique d'une carte AES/MVS. Pour le son en Death Match, suivre le [protocole MiSTer dédié](MISTER_AUDIO_VALIDATION.md).

## 2. Exécuter une première passe

Les quantités suivantes sont des objectifs de départ proposés. Noter le nombre
réel d'essais et toute interruption. Utiliser les procédures normales du
fabricant pour l'arrêt, le redémarrage et le changement de cartouche ; aucune
modification d'alimentation ni mesure sous tension n'est demandée ici.

| Parcours | Objectif proposé par combinaison | Points à observer | État initial |
|---|---:|---|---|
| Démarrage à froid | 10 | Logo, titre, sélection, premier combat. Noter le délai d'arrêt réellement appliqué. | NOT RUN |
| Reset | 10 | Noter le bouton ou menu exact, la scène de départ et le retour obtenu. Séparer reset de carte, reset du cœur et relancement du chargeur. | NOT RUN |
| NORMAL | 1 combat solo et 1 à deux joueurs | Sélection, introduction, combat, résultat ; image, commandes et son. | NOT RUN |
| DEATH MATCH | 1 combat dans chacune des 8 arènes | Nom/capture de l'arène, sol et lettrage, décor, pièges, palettes, résultat. | NOT RUN |
| Continue solo | 10 passages | Défaite → Continue → personnages → mode → combat suivant. | NOT RUN |
| Continue après versus | 10 passages | Même chaîne ; noter le perdant, qui appuie Start et les joueurs présents à chaque sélection. | NOT RUN |

Pour Continue, filmer le fond de PLAYER SELECT avant la première partie puis
après la reprise. Filmer aussi NORMAL/DEATH MATCH et les textes Level/Credits
sur MODE SELECT. Si le parcours attendu n'est pas atteint, noter
`NOT OBSERVED` ; ne pas compter l'essai comme réussi. Une défaite obtenue en
modifiant la RAM doit être étiquetée « accélérée » et séparée du jeu naturel.

Un reset, blocage ou défaut visuel suffit à conserver une anomalie, même si les
essais suivants réussissent. Ne pas remplacer un essai échoué par sa relance.
Après un changement de ROM, BIOS, firmware ou matériel, ouvrir une nouvelle
combinaison et conserver la fiche précédente.

## 3. Journal des essais

Ajouter une ligne par tentative, y compris les essais interrompus. `PASS`
signifie ici « parcours terminé, aucune anomalie observée sur cet essai ».
`FAIL` désigne une anomalie observée ; `INCOMPLETE` une observation inutilisable.

| Essai | Départ et parcours | Personnages / arène | Résultat | Symptôme et instant vidéo | Preuves |
|---|---|---|---|---|---|
| À renseigner | À renseigner | À renseigner | NOT RUN | — | — |

```text
Tentatives : 0
Parcours terminés sans anomalie observée : 0
Tentatives avec anomalie : 0
Interrompues / non observées : 0
Identifiants des échecs conservés : aucun essai effectué
```

## 4. Conserver les preuves utiles

- **Vidéo avec son** : inclure l'action précédant le défaut, la transition et
  son résultat. Donner l'identifiant de l'essai et le timecode ; conserver aussi
  un passage sans anomalie sur la même combinaison lorsqu'il existe.
- **Photos** : références visibles de la machine, cartouche, alimentation et
  écrans de version/réglages. Une ouverture de l'appareil n'est pas nécessaire.
- **Rapports et traces disponibles** : `report.json`, `result.json`,
  `trace.jsonl`, journal MAME et captures FIX/palette du parcours correspondant.
  Un replay MAME doit être identifié comme tel, avec ses propres hashes.
- **Capture matérielle déjà disponible** : préciser les signaux, l'échelle
  temporelle et l'instant de l'anomalie. Décrire le fait observé, par exemple
  « retour au BIOS », et conserver la cause supposée séparément.

Joindre ces preuves au [formulaire de compatibilité matérielle](https://github.com/nic034/worldheroesperfectR/issues/new?template=hardware-compatibility.yml).
Le formulaire prépare un signalement ; son ouverture ne publie rien. Les
répertoires d'exécution peuvent contenir des copies de ROM et de BIOS : joindre
les rapports, traces et captures utiles, pas ces copies.
