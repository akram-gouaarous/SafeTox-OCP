# SafeTox-OCP

## 1. Lancer l’application sous Windows avec le fichier .bat

L’application web principale nécessite [Python 3.10 ou plus récent](https://www.python.org/downloads/windows/). Elle ne demande aucune bibliothèque Python supplémentaire.

1. Si vous avez déjà le projet sur votre PC, passez à l’étape 2. Sinon, connectez-vous à GitHub avec le compte invité, ouvrez [le dépôt privé SafeTox-OCP](https://github.com/akram-gouaarous/SafeTox-OCP) et choisissez **Code → Download ZIP**. Dans l’Explorateur Windows, faites un clic droit sur le ZIP puis choisissez **Extraire tout**.
2. Ouvrez le dossier qui contient à la fois `Interface_web`, `TAF2_Plan`, `TAF3_Propagation` et `TAF4_Evacuation`. C’est la **racine du projet**. Après extraction, il peut y avoir deux dossiers `SafeTox-OCP-main` imbriqués.
3. Double-cliquez sur **Web - Application SafeTox sur plan OCP.bat**. Gardez la fenêtre du terminal ouverte pendant la simulation.
4. La carte du site s’ouvre dans votre navigateur. Si elle ne s’ouvre pas automatiquement, copiez l’adresse complète affichée après `SafeTox-OCP` dans le terminal et collez-la dans votre navigateur. Elle commence par `http://127.0.0.1:` et le numéro de port peut changer à chaque lancement.

Pour arrêter le serveur, appuyez sur **Ctrl + C** dans le terminal.

## 2. Si le contrôle intelligent des applications Windows bloque le .bat

Laissez les protections Windows activées. Si vous avez récupéré le projet depuis le dépôt de l’équipe, vous pouvez lancer le serveur Python directement depuis [Visual Studio Code](https://code.visualstudio.com/).

1. Dans VS Code, choisissez **Fichier → Ouvrir le dossier** et sélectionnez la racine du projet décrite ci-dessus.
2. Choisissez **Terminal → Nouveau terminal**. Utilisez **PowerShell** pour les commandes ci-dessous.
3. Vérifiez la version de Python, puis lancez l’application.

```powershell
py -3 --version
py -3 -m Interface_web.safetox_web
```

Si la commande `py` est introuvable, essayez ces deux commandes à la place.

```powershell
python --version
python -m Interface_web.safetox_web
```

Si aucune commande ne fonctionne ou si la version est antérieure à 3.10, installez Python puis fermez et rouvrez VS Code. Une fois le serveur démarré, gardez le terminal ouvert comme avec le lanceur Windows.

## 3. Si Python affiche « No module named 'Interface_web' »

`Interface_web` est un dossier du projet. Il n’y a rien à installer avec `pip`. Vérifiez d’abord où se trouve le terminal PowerShell.

```powershell
Get-Location
Get-ChildItem -Name
Test-Path .\Interface_web\safetox_web.py
```

Si la dernière commande affiche **False**, choisissez le cas qui correspond à votre situation.

| Ce que vous voyez dans le terminal | Action |
|---|---|
| La liste contient uniquement un autre dossier `SafeTox-OCP-main` | Entrez dans ce dossier avec `cd .\SafeTox-OCP-main`. |
| Le chemin se termine par `Interface_web` et la liste contient `safetox_web.py` | Remontez à la racine avec `cd ..`. |
| Vous êtes dans un autre dossier | Ouvrez la racine du projet dans VS Code et créez un **nouveau terminal**. |
| Le fichier `safetox_web.py` manque dans `Interface_web` | Téléchargez de nouveau le ZIP du dépôt et extrayez-le entièrement dans un nouveau dossier. |

Relancez `Test-Path .\Interface_web\safetox_web.py`. Quand le résultat est **True**, exécutez `py -3 -m Interface_web.safetox_web` ou `python -m Interface_web.safetox_web` selon la commande disponible.

## Dossiers et ateliers

| Dossier | Travail | Lanceur à la racine |
|---|---|---|
| TAF2_Plan | Préparation du plan et classification des cellules | TAF2 - Editeur du plan.bat |
| TAF3_Propagation | Simulation Python sur matrice 25 × 25 | TAF3 - Atelier de risque statique.bat |
| TAF4_Evacuation | Carte de propagation et itinéraires de Dijkstra | TAF4 - Atelier evacuation.bat |
| Interface_web | Accès direct à la carte de simulation | Web - Application SafeTox sur plan OCP.bat |
| Archives | Anciennes copies et archive ZIP | |

Les applications utilisent le plan du TAF2 dans TAF2_Plan/plan_ocp/sorties. Pour corriger le plan partagé, utiliser le lanceur du TAF2.

La variante exponentielle temporelle se lance avec **TAF3 - Atelier de risque temporel.bat** dans la racine. Ce lanceur ouvre l’atelier Python 25 × 25 dans TAF3_Propagation/app_temporel.py. La variante web exponentielle est accessible directement dans TAF3_Propagation/propagation_temporelle/index.html. L’ancienne démonstration est conservée dans TAF4_Evacuation/temporel.
Pour la démo web temporelle avec lecture accélérée, ouvrir **Web - Demo temporelle sur grille fictive.bat**.
