# Plan OCP Jorf Lasfar — grille de 5 m

## Démarrage

Python 3.10 ou plus récent, avec Pillow et numpy :

    python -m pip install -r requirements.txt
    python classifier_plan.py
    python classifier_plan.py --edit

Sous Windows, après installation des dépendances, double-cliquer sur `TAF2 - Editeur du plan.bat` à la racine du projet. Le traitement est local et fonctionne sans Internet une fois les dépendances installées.

Le script utilise par défaut l'image fournie, située à côté de lui. Les chemins ne dépendent pas du dossier depuis lequel il est lancé. Exemple avec un autre fichier :

    python classifier_plan.py autre_plan.png --crop 14 143 1176 1012 --output autres_sorties --corrections autres_corrections.json

## Image inspectée et cadrage

Source : 1448 × 1086 pixels. Cadrage automatique détecté sur les pointillés rouges : gauche 14, haut 143, droite 1176, bas 1012 (droite et bas exclus). Le plan obtenu fait 1162 × 869 pixels, sans bandeau ni légende. Le cadrage est l'enveloppe rectangulaire de la limite du site : quelques pixels extérieurs subsistent aux angles arrondis. Les voies ferrées et bandes extérieures ne sont pas incluses.

On suppose que ce rectangle représente 400 m horizontalement et 350 m verticalement. Cela donne 80 colonnes × 70 lignes, soit 5600 cellules de 25 m². Origine en haut à gauche, x vers la droite et y vers le bas. Les indices ligne/colonne commencent à zéro. Les cellules sont métriquement carrées mais apparaissent rectangulaires sur cette illustration : son rapport largeur/hauteur n'est pas 400/350. L'image n'est volontairement pas déformée. La barre d'échelle dessinée n'a pas servi au calibrage et les dimensions réelles doivent être vérifiées sur un plan coté.

## Méthode et codes

- 0, indéterminé (orange) : cellule ambiguë ou insuffisamment couverte.
- 1, voie candidate (bleu) : gris de chaussée, sélection par couleurs, fermeture morphologique et filtrage des petites composantes connexes.
- 2, obstacle candidat (rouge) : teintes de bâtiments, équipements, cuves et bassin. Les cours beige sont incluses par prudence.
- 3, espace libre apparent (vert) : végétation. Cette classe ne signifie pas que le terrain est praticable.

Les masques restent à la résolution native. Dans chaque cellule, le programme calcule la fraction occupée par chaque classe. Priorité obstacle dès 15 % ; voie si au moins 55 % et moins de 5 % d'obstacle ; espace libre si au moins 60 % et moins de 5 % d'obstacle ; sinon indéterminé. Ces seuils sont explicites dans aggregate() et dans les métadonnées.

## Fichiers produits dans sorties

- plan_recadre.png : pixels du cadrage original, sans rééchantillonnage.
- plan_quadrille.png : image originale avec lignes de 5 m ; lignes accentuées tous les 25 m.
- plan_quadrille.svg : même image incorporée, quadrillage vectoriel autonome.
- classification.png : aperçu avec couleurs translucides par cellule.
- classes_pixels.png : masque à valeurs entières 0 à 3 (visuellement presque noir ; ce n'est pas une image de présentation).
- masque_*.png : quatre masques binaires, blanc = classe présente.
- matrice_80x70.csv : 70 lignes et 80 colonnes, séparateur point-virgule, sans en-tête.
- cellules.csv : 5600 lignes détaillées avec centres en mètres, classe finale et fractions des masques.
- corrections_cellules.csv : -1 = pas de correction ; 0 à 3 = classe imposée.
- metadonnees.json : cadrage, dimensions, classes, seuils et effectifs.

## Correction manuelle

Lancer avec --edit. Choisir une classe puis cliquer sur une cellule pour l'imposer. Clic droit : supprimer la correction de cette cellule. Le bouton « Enregistrer et exporter » sauvegarde corrections.json et régénère les sorties. À la fermeture, une question permet d'enregistrer ou d'abandonner les dernières modifications. La fenêtre peut réduire l'aperçu pour l'écran ; les exports restent à la résolution native.

Les corrections de cellules modifient la matrice et le rendu de classification, pas les masques de pixels. Les fractions dans cellules.csv continuent donc à décrire les masques ; la colonne correction_manuelle signale les remplacements.

Pour corriger une géométrie précise, on peut ajouter des polygones dans corrections.json puis relancer le script. Exemple de structure (coordonnées fictives, à adapter, ne pas appliquer tel quel) :

    "polygons": [
      {"class": 2, "points_m": [[10,10], [20,10], [20,20], [10,20]]}
    ]

Ces polygones utilisent le même repère de 400 × 350 m et modifient réellement les masques avant agrégation. Le dernier polygone a priorité en cas de chevauchement. Les corrections de cellules ont ensuite la priorité finale. Pour une autre image, utiliser un fichier --corrections distinct. Un changement de cadrage incompatible est refusé.

## Limites constatées

Le plan est une illustration avec ombres, textes, pictogrammes et flèches superposés, pas une couche SIG. Le programme ne reconstitue pas les détails cachés : il n'utilise ni reconnaissance sémantique entraînée ni plan technique vectoriel. Des équipements gris peuvent être pris pour de la voirie ; des cours beige pour des bâtiments. Les flèches vertes et étiquettes peuvent interrompre les voies. Le bassin est traité comme obstacle. Les arbres, clôtures fines et petites installations ne sont pas tous correctement séparés. Les cellules mixtes et les seuils conservateurs fragmentent certaines voies.

Les fichiers fournis sont le résultat automatique, sans correction manuelle prétendue. Il faut contrôler visuellement les voies, les accès, les limites des emprises et les zones de rassemblement. Une grille de 5 m peut supprimer des passages étroits ; une cellule classée voie ne garantit ni continuité ni largeur de passage. Ce résultat n'est pas un réseau d'évacuation validé et ne tient compte d'aucune concentration d'ammoniac.

Le PNG ne réduit pas le plan à 80 × 70 pixels. Le SVG garde le quadrillage net au zoom mais ne peut pas créer de détails absents de l'image raster originale.
