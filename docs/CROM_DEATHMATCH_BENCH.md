# Banc ROM C de WHP R — Death Match

Le banc ouvre deux fichiers `.neo`, la référence WHP R à C de 64 Mio et le candidat qui relocalise ses graphismes Death Match dans les 32 premiers Mio. Il inventorie l’intégralité des régions C, puis charge en MAME quatre cartouches temporaires issues de ces deux fichiers. Les ROM et les BIOS sont fournis séparément par l’utilisateur.

| Variante | Lecture C simulée |
|---|---|
| `reference` | Lecture standard de la version de référence |
| `reference_alias` | Moitié basse de la référence visible aux deux adresses du bit 18 |
| `c32` | Lecture standard du candidat C32 |
| `c32_alias` | Moitié basse de C32 visible aux deux adresses du bit 18 |

## Utilisation

Python 3.10 ou plus récent et MAME compilé avec Lua. Le banc a été exécuté avec MAME 0.276 et UniBIOS 4.0. Placer les archives BIOS `aes.zip` et, pour le profil MVS, `neogeo.zip` dans le même dossier. Le dossier de résultats doit être nouveau. Les fichiers d’entrée restent en lecture seule.

Depuis le dépôt, lancer `tools/mame/crom_deathmatch.py`. Dans le ZIP autonome, lancer `crom_deathmatch.py` depuis le dossier `banc` en conservant les Lua à côté.

```powershell
py -3.10 crom_deathmatch.py --reference WHPR.neo --c32 WHPR_NeoSD_C32_Test.neo --bios-dir C:\MAME\roms --mame C:\MAME\mame.exe --output resultats-aes --extended --jobs 2
```

Sans `--extended`, le banc rejoue l’introduction, la marche, les sauts, le décompte, le résultat et le bonus des huit arènes. Le scénario provoque un K.-O. en écrivant dans la RAM de test afin d’atteindre le résultat en temps borné. Avec `--extended`, il rejoue également les cinq pièges et vérifie leurs réactions et dégâts. Le profil AES ajoute le tirage à deux joueurs et la défaite avec carte virtuelle, jusqu’à Data Save, Game Over et Best Heroes.

| Option | Effet |
|---|---|
| `--static` | Vérifie l’ensemble des octets C et les empreintes des fichiers. MAME et les BIOS deviennent facultatifs. |
| `--system mvs` | Exécute les scénarios compatibles sur le système arcade. |
| `--stage 18 1c` | Restreint le parcours aux arènes demandées. Les identifiants sont en hexadécimal. `1c` désigne la cage. |
| `--sample-every 1` | Lit les sprites à chaque VBL. La cadence par défaut est une image sur trois, avec relevés supplémentaires aux transitions et aux captures. |
| `--select-delay 17` | Décale la validation du mode solo pour explorer les variantes de décor. Le numéro tiré figure dans `placement.tsv`. |
| `--jobs 2` | Limite le nombre de processus MAME simultanés. |

## Lecture des résultats

| Fichier | Contenu |
|---|---|
| `rapport.md`, `rapport.json` | Résultat et SHA-256 des entrées. Le JSON conserve les détails de chaque exécution. |
| `rom_c.csv`, `pages_c.csv` | CRC32/SHA-256 de chaque composant C pair ou impair, occupation et empreinte de chaque page de 256 tuiles. |
| `captures.csv` | SHA-256 des pixels bruts de chaque capture, comparés sans les métadonnées PNG. |
| `couverture.csv` | Par scène, nombre de tuiles distinctes, nulles et touchées par l’alias. |
| `adresses_a_examiner.csv` | Adresses avec le bit 18 actif dans C32 ou dont la lecture simulée est hors de la région C. |
| `scb1.tsv` | Numéros des tuiles et attributs de sprite, palette, rangée, premier et dernier relevés. Les groupes d’auto-animation ajoutent les quatre ou huit tuiles possibles. |
| `placement.tsv` | Banque de programme, variante de décor, caméra X, positions des joueurs et empreinte des SCB2 à SCB4 sur chaque image relevée. |
| `mame.log`, `*.png` | Journal et images capturées pour chaque scénario et variante. |

Le contrôle statique vérifie la relocalisation des trois blocs importés, les blancs réservés et l’identité des autres octets C. Le contrôle dynamique exige le franchissement des phases du scénario, l’absence d’adresses C32 problématiques et des pixels et traces identiques entre C32 et C32 avec alias. Le banc relève aussi les écarts entre la référence complète et C32 complète pour faciliter l’inspection visuelle.

Dans la cage, le compteur de caméra horizontale doit rester à zéro pendant le combat. Avec les deux ROM testées, les délais de sélection 0, 17 et 51 reproduisent les ciels de jour, de coucher de soleil et de nuit. Les délais 0 et 17 reproduisent les deux variantes de l’arène 0x18. Les captures et les traces de placement permettent d’examiner l’animation verticale et les colonnes du décor séparément. La liste SCB1 relève les colonnes actives selon la hauteur et le chaînage, même quand une colonne se trouve hors champ ou derrière un autre sprite.

Le banc émule un défaut précis de lecture C. Une campagne sur NeoSD et MiSTer physiques reste nécessaire pour valider leur chargement et leur rendu. Le contrôle dynamique couvre les personnages, décors et interactions effectivement traversés par les scénarios. L’inventaire binaire couvre toute la C-ROM, y compris les pages que ces scénarios ne visitent pas.

## Décalage du texte au sol des rings

Le parcours de 1 400 images en solo sur Skinhead (arène `0x1B`) a donné la même trace avec la ROM publiée, C32 et C32 avec alias. Sur 47 765 lignes échantillonnées, 79 interruptions ont omis l’écriture de position. Deux images ont dépassé 8 px d’écart, avec un maximum de 15 px. L’image 3413 a conservé X=126 sur les lignes 234 à 236, alors que la table demandait X=136, X=139 puis X=141. Le relevé du moteur de sprites n’a enregistré aucun dépassement de capacité par ligne pendant ce parcours.

`tools/mame/raster_detail.lua` et son fichier `floor_errors.tsv` permettent de retrouver les coordonnées X prévues et observées, ainsi que l’instruction interrompue. Le décalage ponctuel du texte subsiste avec la relocalisation C32 et relève de l’écriture de perspective du sol pendant les interruptions vidéo.

La revue des huit arènes a identifié deux sols portant du texte, Exploding Spike (`0x17`) et Skinhead (`0x1B`). Pour chacune, le banc a mesuré 1 500 images actives par parcours. En AES, les trois parcours couvrent combat rapproché, déplacements avec sauts et J1 sans entrée. Le parcours MVS reproduit les déplacements et sauts.

| Arène | Écart maximal AES | Écart maximal MVS | Images MVS avec un écart > 8 px |
|---|---:|---:|---:|
| Exploding Spike | 8 px | 90 px | 31 |
| Skinhead | 15 px | 90 px | 29 |

Les deux pics en MVS ont été mesurés dans la séquence de sauts, au bas de l’image, pendant les écritures de colonnes SCB1. Le réglage expérimental appliqué aux boucles de colonnes a augmenté les écarts sur Exploding Spike. La variante qui autorise l’écriture raster au retour `0xFA06` a réduit le nombre d’images touchées en MVS de 31 à 3 et de 29 à 5. Elle a porté le pire écart de Skinhead à 106 px. Les mesures de la version publiée figurent dans le tableau.
