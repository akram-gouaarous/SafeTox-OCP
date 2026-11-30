"""TAF4 — Chemin d'évacuation par l'algorithme de Dijkstra.

Module de calcul pur (bibliothèque standard uniquement), utilisé par
evacuation_app.py et par test_evacuation.py.

Grille : matrice 80 × 70 issue du TAF2 (plan_ocp/sorties/matrice_80x70.csv),
cellules de 5 m. Codes : 0 indéterminé, 1 voie, 2 obstacle, 3 espace libre,
4 sortie.

Étape 1 — plus court chemin : coût d'un pas = longueur (1 ou √2 cellule)
          × facteur du type de terrain.
Étape 2 — intégration du risque (modèle du TAF3, R = I · exp(−α · d)) :
          coût d'un pas = longueur × facteur terrain × (1 + λ · R / 100),
          et les cellules où R ≥ seuil de blocage deviennent infranchissables.
"""
from __future__ import annotations

import csv
import heapq
import math
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'TAF2_Plan'
MATRIX_FILE = ROOT / 'plan_ocp' / 'sorties' / 'matrice_80x70.csv'
CELL_M = 5.0

INDETERMINE, VOIE, OBSTACLE, LIBRE, SORTIE = 0, 1, 2, 3, 4
NAMES = {0: 'indéterminé', 1: 'voie', 2: 'obstacle', 3: 'espace libre', 4: 'sortie'}

# Facteur multiplicatif du coût selon le terrain ; None = infranchissable.
DEFAULT_TERRAIN = {VOIE: 1.0, SORTIE: 1.0, LIBRE: 1.5, INDETERMINE: 3.0, OBSTACLE: None}

# 8 voisins : (dl, dc, longueur en cellules)
MOVES = [(-1, 0, 1.0), (1, 0, 1.0), (0, -1, 1.0), (0, 1, 1.0),
         (-1, -1, math.sqrt(2)), (-1, 1, math.sqrt(2)),
         (1, -1, math.sqrt(2)), (1, 1, math.sqrt(2))]


def load_matrix(path: Path = MATRIX_FILE) -> list[list[int]]:
    with open(path, encoding='utf-8-sig', newline='') as f:
        return [[int(v) for v in row] for row in csv.reader(f, delimiter=';') if row]


def exits_of(grid) -> list[tuple[int, int]]:
    return [(l, c) for l, row in enumerate(grid) for c, v in enumerate(row) if v == SORTIE]


@dataclass
class Source:
    """Source toxique (modèle TAF3). Position en (ligne, colonne), α en cellule⁻¹."""
    ligne: int
    colonne: int
    intensite: float = 100.0
    alpha: float = 0.08

    def risk(self, l: int, c: int) -> float:
        d = math.hypot(l - self.ligne, c - self.colonne)
        return self.intensite * math.exp(-self.alpha * d)


def risk_grid(rows: int, cols: int, source: Source | None) -> list[list[float]]:
    if source is None:
        return [[0.0] * cols for _ in range(rows)]
    return [[source.risk(l, c) for c in range(cols)] for l in range(rows)]


@dataclass
class Result:
    chemin: list[tuple[int, int]] = field(default_factory=list)
    cout: float = math.inf
    longueur_m: float = 0.0
    risque_max: float = 0.0
    exposition: float = 0.0          # Σ R × longueur (m) : indicateur de dose cumulée
    sortie: tuple[int, int] | None = None
    noeuds_explores: int = 0
    message: str = ''

    @property
    def trouve(self) -> bool:
        return bool(self.chemin)


def dijkstra(grid, start, exits=None, risk=None, lam: float = 0.0,
             block_threshold: float | None = None, terrain=None,
             diagonals: bool = True) -> Result:
    """Plus court chemin (au sens du coût) de `start` vers la sortie la plus proche.

    grid            : matrice de codes (lignes × colonnes)
    start           : (ligne, colonne)
    exits           : liste de cellules cibles ; par défaut les cellules codées 4
    risk            : matrice R (même taille) ou None
    lam             : poids du risque λ (0 = distance seule)
    block_threshold : cellules avec R ≥ seuil interdites (sauf la cellule de départ)
    """
    terrain = DEFAULT_TERRAIN if terrain is None else terrain
    rows, cols = len(grid), len(grid[0])
    targets = set(exits_of(grid) if exits is None else exits)
    if not targets:
        return Result(message='Aucune sortie définie.')
    sl, sc = start
    if not (0 <= sl < rows and 0 <= sc < cols):
        return Result(message='Point de départ hors de la grille.')
    if terrain.get(grid[sl][sc]) is None:
        return Result(message='Le point de départ est sur un obstacle.')

    def factor(l, c):
        f = terrain.get(grid[l][c])
        if f is None:
            return None
        if risk is not None:
            r = risk[l][c]
            if block_threshold is not None and r >= block_threshold and (l, c) != start:
                return None
            f *= 1.0 + lam * r / 100.0
        return f

    moves = MOVES if diagonals else MOVES[:4]
    dist = {start: 0.0}
    prev: dict[tuple[int, int], tuple[int, int]] = {}
    heap = [(0.0, sl, sc)]
    done = set()
    goal = None
    while heap:
        d, l, c = heapq.heappop(heap)
        if (l, c) in done:
            continue
        done.add((l, c))
        if (l, c) in targets:
            goal = (l, c)
            break
        for dl, dc, length in moves:
            nl, nc = l + dl, c + dc
            if not (0 <= nl < rows and 0 <= nc < cols) or (nl, nc) in done:
                continue
            if dl and dc:  # pas de coupe d'angle entre deux obstacles
                if factor(l, nc) is None or factor(nl, c) is None:
                    continue
            f = factor(nl, nc)
            if f is None:
                continue
            nd = d + length * f
            if nd < dist.get((nl, nc), math.inf):
                dist[(nl, nc)] = nd
                prev[(nl, nc)] = (l, c)
                heapq.heappush(heap, (nd, nl, nc))

    if goal is None:
        return Result(noeuds_explores=len(done),
                      message='Aucun chemin vers une sortie avec ces contraintes.')
    path = [goal]
    while path[-1] != start:
        path.append(prev[path[-1]])
    path.reverse()
    return summarize(path, dist[goal], risk, len(done))


def summarize(path, cost, risk, explored) -> Result:
    length = rmax = expo = 0.0
    for (l0, c0), (l1, c1) in zip(path, path[1:]):
        step = math.hypot(l1 - l0, c1 - c0) * CELL_M
        length += step
        if risk is not None:
            r = (risk[l0][c0] + risk[l1][c1]) / 2
            expo += r * step
    if risk is not None:
        rmax = max(risk[l][c] for l, c in path)
    return Result(chemin=path, cout=cost, longueur_m=length, risque_max=rmax,
                  exposition=expo, sortie=path[-1], noeuds_explores=explored,
                  message='Chemin trouvé.')
