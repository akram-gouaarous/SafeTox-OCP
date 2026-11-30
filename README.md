# SafeTox-OCP

| Dossier | Travail | Lanceur à la racine |
|---|---|---|
| TAF2_Plan | Préparation du plan et classification des cellules | TAF2 - Editeur du plan.bat |
| TAF3_Propagation | Simulation Python sur matrice 25 × 25 | TAF3 - Atelier de risque statique.bat |
| TAF4_Evacuation | Carte de propagation et itinéraires de Dijkstra | TAF4 - Atelier evacuation.bat |
| Interface_web | Application web avec compte de démonstration | Web - Application SafeTox sur plan OCP.bat |
| Archives | Anciennes copies et archive ZIP | |

Les applications utilisent le plan du TAF2 dans TAF2_Plan/plan_ocp/sorties. Pour corriger le plan partagé, utiliser le lanceur du TAF2.

La variante exponentielle temporelle se lance avec **TAF3 - Atelier de risque temporel.bat** dans la racine. Ce lanceur ouvre l’atelier Python 25 × 25 dans TAF3_Propagation/app_temporel.py. La variante web exponentielle est accessible directement dans TAF3_Propagation/propagation_temporelle/index.html. L’ancienne démonstration est conservée dans TAF4_Evacuation/temporel.
Pour la démo web temporelle avec lecture accélérée, ouvrir **Web - Demo temporelle sur grille fictive.bat**.
